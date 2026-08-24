#!/usr/bin/env bash
# One-command setup for macOS/Linux (behavior 6: stranger can run it).
# Usage: ./setup.sh

set -euo pipefail

echo "=== SuperDocs setup ==="

# 1. Python virtual environment
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

# 2. Backend dependencies
echo "Installing backend dependencies..."
pip install -q -r requirements.txt

# 3. Environment file
if [ ! -f ".env" ]; then
    echo "Creating .env from .env.example..."
    cp .env.example .env
fi

# 4. PostgreSQL via Docker
echo "Starting PostgreSQL (pgvector)..."
docker compose up -d

for i in $(seq 1 30); do
    status=$(docker inspect --format '{{.State.Health.Status}}' superdocs-postgres 2>/dev/null || true)
    if [ "$status" = "healthy" ]; then break; fi
    sleep 2
done

if [ "$status" != "healthy" ]; then
    echo "PostgreSQL did not become healthy" >&2
    exit 1
fi

# 5. pgvector extension (idempotent)
docker exec superdocs-postgres psql -U superdocs -d superdocs \
    -c "CREATE EXTENSION IF NOT EXISTS vector;" > /dev/null

# 6. Migrations
echo "Applying migrations..."
alembic upgrade head

# 7. Frontend dependencies
if [ ! -d "frontend/node_modules" ]; then
    echo "Installing frontend dependencies..."
    (cd frontend && npm install --silent)
fi

echo ""
echo "=== Setup complete ==="
echo "Backend :  python -m uvicorn backend.app.main:app --reload"
echo "Frontend:  cd frontend && npm run dev"
echo "Tests   :  python -m pytest backend/tests -q"