import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = the directory that contains backend/, alembic/, and .env.
# config.py lives at <repo>/backend/app/core/config.py -> parents[0]=core,
# [1]=app, [2]=backend, [3]=repo root.
_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str

    # Directory where uploaded documents are stored. Defaults to <repo>/uploads
    # so the path is stable regardless of the process working directory. Override
    # with UPLOADS_DIR (e.g. a mounted volume) in production.
    uploads_dir: str = str(_REPO_ROOT / "uploads")

    openai_api_key: str = ""
    superdocs_api_key: str = ""
    supervisor_api_key: str = ""

    # Comma-separated list of allowed CORS origins (for the API + the
    # frontend host). Defaults to the local dev pairs: the Task 1 Vite
    # frontend (5173), the Next.js portfolio dev server (3000), and the
    # deployed Vercel production portfolio (Task 2 live demos).
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000,"
        "https://docktask-abhay-portfolio.vercel.app"
    )

    # Generic OpenAI-compatible provider for CHAT/analysis (LM Studio, Groq,
    # OpenRouter, etc.). Used when openai_api_key is empty. llm_base_url
    # defaults to OpenAI.
    llm_base_url: str = ""
    llm_api_key: str = ""

    # Optional DEDICATED embeddings provider. Chat and embeddings can be
    # routed to independent OpenAI-compatible endpoints (e.g. chat on Groq
    # + embeddings on OpenAI/other). When EMBEDDING_API_KEY is empty, the
    # chat provider is reused for embeddings IF it is known to serve OpenAI
    # text embeddings (OpenAI or GitHub Copilot); providers like Groq that
    # do NOT serve text embeddings fall back gracefully instead of failing.
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model: str = "text-embedding-3-small"

    # Deliverable generation context/token controls. These limit how much
    # evidence and how many output tokens the deliverable LLM prompt can use,
    # keeping requests comfortably within provider token-rate limits.
    deliverable_max_evidence: int = 25
    deliverable_max_excerpt_chars: int = 300
    deliverable_max_summary_chars: int = 300
    deliverable_max_tokens: int = 2500

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in {"prod", "production"}


settings = Settings()