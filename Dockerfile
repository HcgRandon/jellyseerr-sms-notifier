FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py .

# Create config directory
RUN mkdir -p /config

# Expose port
EXPOSE 5000

# Run the application
CMD ["python", "app.py"]
