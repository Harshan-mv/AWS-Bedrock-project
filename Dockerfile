FROM python:3.11-slim

# Create a non-root user for security
RUN adduser --disabled-password --gecos "" appuser

WORKDIR /app

# Install dependencies first for better Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py analyzer.py ./
COPY templates ./templates
COPY static ./static

# Run as non-root user
USER appuser

EXPOSE 5000

ENV PORT=5000 \
    PYTHONUNBUFFERED=1

# Call /health without requiring curl inside the slim image
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; port = os.getenv('PORT', '5000'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=3)" || exit 1

CMD ["sh", "-c", "gunicorn -w 2 -b 0.0.0.0:${PORT} app:app"]
