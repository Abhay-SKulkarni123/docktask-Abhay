"""
Regression tests for the deployed CORS configuration.

These verify that the Vercel production portfolio origin may preflight the
real Task 2 endpoints (/training-packet, /report) so the live demos can reach
this Render-deployed API from the browser. A preflight failure shows up as an
OPTIONS -> 4xx response (the browser then blocks the real POST), which is the
exact production issue being guarded against here.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)

# Production origin deployed on Vercel that hosts the Task 2 live demos.
PROD_ORIGIN = "https://docktask-abhay-portfolio.vercel.app"
# The Task 2 endpoints the portfolio calls from the browser.
TASK2_PATHS = ("/training-packet", "/report")


def _preflight(path: str, origin: str, request_method: str = "POST"):
    return client.options(
        path,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": request_method,
            "Access-Control-Request-Headers": "content-type",
        },
    )


def test_task2_endpoints_accept_prod_portfolio_preflight() -> None:
    for path in TASK2_PATHS:
        response = _preflight(path, PROD_ORIGIN)
        assert response.status_code == 200, path
        assert response.headers.get("access-control-allow-origin") == PROD_ORIGIN
        assert "post" in response.headers.get(
            "access-control-allow-methods", ""
        ).lower()
        assert "content-type" in response.headers.get(
            "access-control-allow-headers", ""
        ).lower()


def test_task2_endpoints_send_credentials_header_for_prod_origin() -> None:
    for path in TASK2_PATHS:
        response = _preflight(path, PROD_ORIGIN)
        assert response.headers.get(
            "access-control-allow-credentials"
        ) == "true"


def test_disallowed_origin_is_not_reflected() -> None:
    """An origin not on the allow-list must not be granted CORS access."""
    response = _preflight("/report", "https://evil.example.com")
    # Starlette rejects the preflight with 400 and omits the allow-origin header.
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
