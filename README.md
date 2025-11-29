# Jellyseerr SMS Notifier

Simple webhook receiver that sends SMS notifications via Twilio when Jellyseerr requests are processed.

## Features

- Receives webhooks from Jellyseerr
- Maps Jellyseerr usernames to one or more phone numbers
- Sends SMS notifications via Twilio
- Supports all Jellyseerr notification types (approved, available, failed, etc.)

## Setup

### 1. Get Twilio Credentials

1. Sign up at [twilio.com](https://www.twilio.com/try-twilio)
2. Get a phone number ($1-2/month)
3. Note your Account SID and Auth Token from the console

### 2. Configure Users

Copy `users.yaml.example` to `users.yaml` and edit:

```yaml
users:
  randon:  # Jellyseerr username
    phones:
      - "+15551234567"  # Phone number in E.164 format
```

### 3. Set Environment Variables

Copy `.env.example` to `.env` and fill in your Twilio credentials.

### 4. Run Locally (for testing)

```bash
pip install -r requirements.txt
export $(cat .env | xargs)
python app.py
```

### 5. Test the webhook

```bash
curl -X POST http://localhost:5000/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "notification_type": "MEDIA_AVAILABLE",
    "subject": "The Matrix",
    "request": {
      "requestedBy_username": "randon"
    }
  }'
```

### 6. Configure Jellyseerr

1. Go to Jellyseerr Settings → Notifications → Webhook
2. Enable Webhook notifications
3. Set Webhook URL to: `http://jellyseerr-sms:5000/webhook` (if in Kubernetes)
4. Set JSON Payload to the provided schema (see Jellyseerr docs)
5. Enable the notification types you want (MEDIA_AVAILABLE, MEDIA_APPROVED, etc.)

## Kubernetes Deployment

Deploy to your homelab cluster using the manifests in `k8s/`

## API Endpoints

- `GET /health` - Health check
- `POST /webhook` - Jellyseerr webhook receiver
- `POST /reload` - Reload user configuration without restart

## Phone Number Format

All phone numbers must be in E.164 format:
- US: `+15551234567`
- UK: `+447911123456`

## Cost

Twilio charges approximately:
- $1-2/month for phone number
- $0.0075 per SMS sent (less than a penny)
