# EventSphere Backend Dockerfile
# Build from repository root: docker compose build backend
# Matches local venv Python major.minor version (3.14)
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    EVENTSPHERE_DB=/data/eventsphere.db \
    REPORTS_DIR=/data/generated_reports \
    OUTBOX_DIR=/data/outbox \
    BACKUPS_DIR=/data/backups \
    SEED_ON_EMPTY=true \
    DEMO_HISTORY_ON_EMPTY=true

WORKDIR /app/backend

# Create non-root user and persistent /data mount directories
RUN groupadd --system appuser && useradd --system --gid appuser --home /app appuser \
    && mkdir -p /data/outbox /data/generated_reports /data/backups /app/docs /app/tools \
    && chown -R appuser:appuser /data /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY tools/backup_db.py /app/tools/backup_db.py
COPY docs/test_results.json /app/docs/test_results.json

RUN chown -R appuser:appuser /data /app

USER appuser

EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]

# Single worker required: bearer tokens, login rate-limiter, and reminder thread live in memory
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
