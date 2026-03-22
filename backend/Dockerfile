# VidSafe Backend — FastAPI Production Container
# Build: docker build -t vidsafe-backend ./backend
# Run:   docker run -p 8000:8000 --env-file .env vidsafe-backend

FROM python:3.11-slim AS base

LABEL maintainer="aiwithdhruv" \
      service="vidsafe-backend" \
      description="VidSafe FastAPI backend — REST API + moderation engine"

WORKDIR /app

# System deps for building Python packages (psycopg2, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps first (cache layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Non-root user for production security
RUN adduser --disabled-password --gecos "" --uid 1001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--loop", "uvloop", "--http", "httptools"]
