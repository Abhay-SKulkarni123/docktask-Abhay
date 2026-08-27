# Render (and other Procfile hosts): run migrations every boot, then start the API.
# This means you never deploy without the latest schema — the #1 "works locally,
# 500 in production" cause for this app.
web: alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
