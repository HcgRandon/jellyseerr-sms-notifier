#!/usr/bin/env python3
"""
Jellyseerr SMS Notifier
Receives webhooks from Jellyseerr and sends SMS notifications via Twilio
"""

import os
import logging
import yaml
from typing import Dict, Any, List
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from twilio.rest import Client

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Jellyseerr SMS Notifier")

# Twilio configuration from environment variables
TWILIO_ACCOUNT_SID = os.getenv('TWILIO_ACCOUNT_SID')
TWILIO_AUTH_TOKEN = os.getenv('TWILIO_AUTH_TOKEN')
TWILIO_PHONE_NUMBER = os.getenv('TWILIO_PHONE_NUMBER')

# Load user phone mapping from config file
USER_PHONE_MAP: Dict[str, Any] = {}
CONFIG_FILE = os.getenv('CONFIG_FILE', '/config/users.yaml')


def load_user_config():
    """Load username to phone number mapping from YAML config"""
    global USER_PHONE_MAP
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                config = yaml.safe_load(f)
                USER_PHONE_MAP = config.get('users', {})
                logger.info(f"Loaded config for {len(USER_PHONE_MAP)} users")
        else:
            logger.warning(f"Config file not found: {CONFIG_FILE}")
    except Exception as e:
        logger.error(f"Failed to load config: {e}")


# Load config on startup
@app.on_event("startup")
async def startup_event():
    load_user_config()
    # Validate Twilio credentials
    required_vars = ['TWILIO_ACCOUNT_SID', 'TWILIO_AUTH_TOKEN', 'TWILIO_PHONE_NUMBER']
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.warning(f"Missing environment variables: {', '.join(missing_vars)}")
        logger.warning("SMS notifications will not work until these are set")


def send_sms(phone_number: str, message: str) -> bool:
    """Send SMS via Twilio"""
    try:
        if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER]):
            logger.error("Twilio credentials not configured")
            return False

        client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

        msg = client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=phone_number
        )

        logger.info(f"SMS sent to {phone_number}: {msg.sid}")
        return True

    except Exception as e:
        logger.error(f"Failed to send SMS to {phone_number}: {e}")
        return False


def get_phone_numbers_for_user(username: str) -> List[str]:
    """Get list of phone numbers for a given username"""
    if not username:
        return []

    user_config = USER_PHONE_MAP.get(username, {})

    # Support both single phone and list of phones
    phones = user_config.get('phones', [])
    if isinstance(phones, str):
        phones = [phones]

    return phones


@app.get('/health')
async def health():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "users_configured": len(USER_PHONE_MAP)
    }


@app.post('/reload')
async def reload_config():
    """Reload user configuration"""
    load_user_config()
    return {
        "status": "success",
        "users_loaded": len(USER_PHONE_MAP)
    }


@app.post('/webhook')
async def webhook(request: Request):
    """
    Jellyseerr webhook endpoint
    Handles various notification types from Jellyseerr
    """
    try:
        data = await request.json()
        logger.info(f"Received webhook: {data}")

        # Extract relevant information
        notification_type = data.get('notification_type', 'unknown')
        event = data.get('event', '')
        subject = data.get('subject', '')
        message_text = data.get('message', '')

        # Get media info
        media = data.get('media') or {}
        media_type = media.get('media_type', 'unknown')  # movie or tv
        media_status = media.get('status', '')

        # Get request info
        req = data.get('request') or {}
        requested_by = req.get('requestedBy_username', '')

        # Build SMS message based on notification type
        sms_message = None
        media_title = subject  # Jellyseerr usually puts the title in subject

        if notification_type == 'MEDIA_APPROVED':
            sms_message = f"✅ Your request for '{media_title}' has been approved and is downloading!"

        elif notification_type == 'MEDIA_AVAILABLE':
            sms_message = f"🎉 '{media_title}' is now available to watch!"

        elif notification_type == 'MEDIA_AUTO_APPROVED':
            sms_message = f"✅ Your request for '{media_title}' has been auto-approved and is downloading!"

        elif notification_type == 'MEDIA_PENDING':
            sms_message = f"⏳ Your request for '{media_title}' is pending approval."

        elif notification_type == 'MEDIA_DECLINED':
            sms_message = f"❌ Your request for '{media_title}' was declined."

        elif notification_type == 'MEDIA_FAILED':
            sms_message = f"⚠️ Download failed for '{media_title}'. Will retry later."

        elif notification_type == 'TEST_NOTIFICATION':
            sms_message = f"🧪 Test notification from Jellyseerr SMS service"
            # For test notifications, we might not have a requested_by user
            # So we'll send to all configured users or skip
            if not requested_by:
                logger.info("Test notification received, no specific user")
                return {"status": "success", "message": "Test received"}

        else:
            # Generic fallback
            if subject and message_text:
                sms_message = f"{subject}: {message_text}"
            elif subject:
                sms_message = subject
            else:
                logger.warning(f"Could not generate message for notification type: {notification_type}")

        # Send SMS if we have a message and a user
        if sms_message and requested_by:
            phone_numbers = get_phone_numbers_for_user(requested_by)

            if not phone_numbers:
                logger.warning(f"No phone numbers configured for user: {requested_by}")
                return {
                    "status": "ignored",
                    "message": f"No phone numbers for user {requested_by}"
                }

            # Send to all phone numbers for this user
            results = []
            for phone in phone_numbers:
                success = send_sms(phone, sms_message)
                results.append({"phone": phone, "success": success})

            all_success = all(r['success'] for r in results)

            if all_success:
                return {
                    "status": "success",
                    "message": "SMS sent to all recipients",
                    "results": results
                }
            else:
                return JSONResponse(
                    status_code=500,
                    content={
                        "status": "partial",
                        "message": "Some SMS failed to send",
                        "results": results
                    }
                )

        elif sms_message:
            logger.warning("SMS message generated but no user found in request")
            return {"status": "ignored", "message": "No user in request"}
        else:
            logger.warning(f"No SMS message generated for notification type: {notification_type}")
            return {"status": "ignored", "message": "No SMS sent"}

    except Exception as e:
        logger.error(f"Error processing webhook: {e}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


if __name__ == '__main__':
    import uvicorn
    port = int(os.getenv('PORT', 5000))
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        proxy_headers=True,
        forwarded_allow_ips="*"
    )
