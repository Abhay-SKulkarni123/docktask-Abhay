 # One-command setup for Windows (behavior 6: stranger can run it).
# Usage: powershell -ExecutionPolicy Bypass -File setup.ps1

$ErrorActionPreference = "Stop"

Write-Host "=== SuperDocs setup ===" -ForegroundColor Cyan

# 1. Python virtual environment
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
}

$activate = ".\.venv\Scripts\Activate.ps1"
if (Test-Path $activate) { & $activate }

# 2. Backend dependencies
Write-Host "Installing backend dependencies..."
pip install -q -r requirements.txt

# 3. Environment file
if (-not (Test-Path ".env")) {
    Write-Host "Creating .env from .env.example..."
    Copy-Item .env.example .env
}

# 4. PostgreSQL via Docker
Write-Host "Starting PostgreSQL (pgvector)..."
docker compose up -d

$healthy = $false
foreach ($i in 1..30) {
    Start-Sleep -Seconds 2
    $status = docker inspect --format "{{.State.Health.Status}}" superdocs-postgres 2>$null
    if ($status -eq "healthy") { $healthy = $true; break }
}
if (-not $healthy) { throw "PostgreSQL did not become healthy" }

# 5. pgvector extension (idempotent)
docker exec superdocs-postgres psql -U superdocs -d superdocs `
    -c "CREATE EXTENSION IF NOT EXISTS vector;" | Out-Null

# 6. Migrations
Write-Host "Applying migrations..."
alembic upgrade head

# 7. Frontend dependencies
Push-Location frontend
try {
    if (-not (Test-Path "node_modules")) {
        Write-Host "Installing frontend dependencies..."
        npm install --silent
    }
} finally {
    Pop-Location
}

Write-Host ""
Write-Host "=== Setup complete ===" -ForegroundColor Green
Write-Host "Backend :  python -m uvicorn backend.app.main:app --reload"
Write-Host "Frontend:  cd frontend; npm run dev"
Write-Host "Tests   :  python -m pytest backend/tests -q"