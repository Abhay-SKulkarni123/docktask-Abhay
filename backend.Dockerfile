# ---------------------------------------------------------------------------
# SuperDocs backend — production image
#
# Build from the repo root so that alembic migrations, the backend package,
# and .env.example are all present:
#
#   docker build -f backend.Dockerfile -t superdocs .
#   docker run -p 8000:8000 --env-file prod.env superdocs
#
# At startup the container runs pending alembic migrations, then starts
# uvicorn. Runtime env vars are required: DATABASE_URL, APP_ENV, CORS_ORIGINS
# (see .env.example and docs/DEPLOYMENT.md).
# ---------------------------------------------------------------------------

FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# ---- dependencies ----------------------------------------------------------
COPY requirements.txt ./
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ---- application -----------------------------------------------------------
COPY backend ./backend
COPY alembic ./alembic
COPY alembic.ini ./
COPY .env.example ./

# Run as a non-root user for defense in depth.
RUN useradd --create-home --uid 10001 superdocs && chown -R superdocs:superdocs /app
USER superdocs

# Uploaded documents land here. Provide a named/external volume at runtime.
RUN mkdir -p /app/uploads

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request,sys; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)" || exit 1

# Run migrations, then start the API.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --workers 2"]
