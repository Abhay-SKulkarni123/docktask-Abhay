import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.runs import router as runs_router
from backend.app.core.database import check_database_connection
from backend.app.api.documents import router as documents_router
from backend.app.api.rules import router as rules_router
from backend.app.api.findings import router as findings_router
from backend.app.api.search import router as search_router
from backend.app.api.training import router as training_router
from backend.app.api.report import router as report_router
from backend.app.api.chat import router as chat_router
from backend.app.core.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(
    title="SuperDocs Document Intelligence Platform",
    description="Agentic document analysis and workflow platform",
    version="0.1.0",
)

app.include_router(runs_router)
app.include_router(documents_router)
app.include_router(rules_router)
app.include_router(findings_router)
app.include_router(search_router)
app.include_router(training_router)
app.include_router(report_router)
app.include_router(chat_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    database_healthy = check_database_connection()

    return {
        "status": "ok" if database_healthy else "degraded",
        "database": "connected" if database_healthy else "unavailable",
    }

@app.get("/")
def root():
    return {
        "name": "SuperDocs API",
        "status": "running"
    }


@app.get("/debug/keys")
async def debug_keys() -> dict:
    """
    Live verification of API keys.

    Performs a real (tiny) call against each provider to confirm the
    configured keys are valid and active.  This endpoint is intended for
    development / debugging only and is disabled in production.
    """
    import httpx

    if settings.is_production:
        return {"error": "This endpoint is disabled in production."}

    result: dict = {
        "openai": {
            "configured": bool(settings.openai_api_key),
            "key_prefix": (settings.openai_api_key[:8] + "...") if settings.openai_api_key else None,
        },
        "superdocs": {
            "configured": bool(settings.superdocs_api_key),
            "key_prefix": (settings.superdocs_api_key[:8] + "...") if settings.superdocs_api_key else None,
        },
    }

    # -- Live OpenAI check (single tiny chat completion) --
    if settings.openai_api_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.openai_api_key)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "Say ok"}],
                max_tokens=3,
            )
            result["openai"].update({
                "live": True,
                "verified": True,
                "model": resp.model,
            })
        except Exception as exc:
            result["openai"].update({
                "live": False,
                "verified": False,
                "error": type(exc).__name__,
                "detail": str(exc)[:200],
            })

    # -- Live SuperDocs check (probe authenticated endpoint) --
    if settings.superdocs_api_key:
        try:
            async with httpx.AsyncClient(
                base_url="https://api.superdocs.app",
                headers={
                    "Authorization": f"Bearer {settings.superdocs_api_key}",
                    "Content-Type": "application/json",
                },
                timeout=15.0,
            ) as http:
                # Try /v1/documents as a lightweight authenticated probe.
                # Any authenticated response (200, 201, 404, 400, etc.) means
                # the key is accepted. Only 401/403 indicates an invalid key.
                resp = await http.get("/v1/documents")
                result["superdocs"].update({
                    "live": True,
                    "verified": resp.status_code != 401 and resp.status_code != 403,
                    "http_status": resp.status_code,
                })
                if resp.status_code in (401, 403):
                    result["superdocs"]["detail"] = "Key rejected (401/403)"
        except httpx.ConnectError:
            result["superdocs"].update({
                "live": False,
                "verified": False,
                "error": "ConnectError",
                "detail": "Could not reach api.superdocs.app",
            })
        except Exception as exc:
            result["superdocs"].update({
                "live": False,
                "verified": False,
                "error": type(exc).__name__,
                "detail": str(exc)[:200],
            })

    return result
