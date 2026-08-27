"""
Shared test fixtures.

Tests run WITHOUT live API keys: the environment is scrubbed before
backend modules are imported, so the deterministic LLM fallback is
always used and no money is spent (behavior 7).

The database URL defaults to the docker-compose PostgreSQL instance.
Set DATABASE_URL to override.
"""

from __future__ import annotations

import os

# ---------------------------------------------------------------------------
# Environment setup — MUST happen before any backend.app import.
#
# conftest.py is imported by pytest before test modules, so these
# variables are in place when backend.app.core.config reads them.
# ---------------------------------------------------------------------------

if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = (
        "postgresql+psycopg2://superdocs:superdocs_dev@localhost:5433/superdocs"
    )

# Force no live API keys during tests — deterministic fallbacks only.
os.environ["OPENAI_API_KEY"] = ""
os.environ["SUPERDOCS_API_KEY"] = ""
os.environ["SUPERVISOR_API_KEY"] = ""
# Disable the auto-detected free GitHub Copilot backend so tests never touch
# the network and always use the deterministic fallback (hermetic by default).
os.environ["SUPERDOCS_DISABLE_COPILOT"] = "1"

import pytest
from fastapi.testclient import TestClient

from backend.app.db.base import Base
from backend.app.db.session import SessionLocal, engine, get_db
import backend.app.models  # noqa: F401 — register all models with Base


@pytest.fixture(scope="session", autouse=True)
def _create_tables():
    """Create all tables once per test session."""
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def db_session():
    """Provide a database session that cleans up after itself."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture()
def client():
    """FastAPI TestClient with dependency overrides applied."""
    from backend.app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def sample_run(client):
    """Create a run via the API and return its JSON representation."""
    response = client.post("/runs")
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def sample_text_file(tmp_path):
    """Create a temporary text file with known content."""
    file_path = tmp_path / "sample_document.txt"
    lines = [
        "Sample Document",
        "",
        "The contract value is 50000 USD.",
        "The delivery date is 2026-12-31.",
        "Payment terms are net 30 days.",
    ]
    file_path.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
    return file_path


@pytest.fixture(autouse=True)
def _no_live_keys(monkeypatch):
    """
    Belt-and-braces guard: even if a test sets an API key by accident,
    ensure no real LLM or SuperDocs calls are made during tests.
    """
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("SUPERDOCS_API_KEY", "")