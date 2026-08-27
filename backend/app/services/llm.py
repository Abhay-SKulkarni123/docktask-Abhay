"""
LLM service for agentic document analysis.

Uses OpenAI when an API key is available. Falls back to a deterministic
implementation when no key is present, so that tests and local development
work without spending money.

All LLM calls are wrapped with tenacity retry logic for resilience.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any

from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
)

from backend.app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Provider resolution
#
# AI output is used when any of these are available (in order of precedence):
#   1. LLM_BASE_URL pointing at Copilot (with LLM_API_KEY or opencode token)
#   2. A saved GitHub Copilot token       -> free, reuses the token opencode
#                                            already stores in auth.json
#   3. LLM_API_KEY (+ LLM_BASE_URL)       -> any OpenAI-compatible endpoint
#   4. OPENAI_API_KEY                     -> OpenAI (paid)
# Otherwise the deterministic fallback is used and ai_degraded is reported.
# ---------------------------------------------------------------------------

_COPILOT_BASE_URL = "https://api.githubcopilot.com"
_COPILOT_HEADERS = {
    "X-GitHub-Api-Version": "2023-07-07",
    "OpenAI-Beta": "messages=v1",
    "editor-version": "opencode/1.0",
    "editor-plugin-version": "opencode/1.0",
    "User-Agent": "opencode/1.0",
}

# Dimension of the embedding vectors produced by the active embedding model
# (text-embedding-3-small via GitHub Copilot). Shared with vector_store so the
# DB vector column, the real client, and the deterministic fallback all agree.
EMBEDDING_MODEL_DIM = 1536


def _copilot_token() -> str | None:
    """Return a GitHub Copilot OAuth token if opencode has one saved."""
    # Explicit opt-out: set SUPERDOCS_DISABLE_COPILOT=1 to run without the free
    # GitHub Copilot backend (e.g. hermetic tests that must not touch network).
    if os.getenv("SUPERDOCS_DISABLE_COPILOT"):
        return None

    auth_path = os.path.join(
        os.path.expanduser("~"),
        ".local",
        "share",
        "opencode",
        "auth.json",
    )
    try:
        with open(auth_path, "r", encoding="utf-8") as fh:
            auth = json.load(fh)
        copilot = auth.get("github-copilot") or {}
        access = copilot.get("access") or copilot.get("token")
        if isinstance(access, str) and access:
            return access
    except (OSError, ValueError):
        return None
    return None


def _provider_config() -> tuple[str, str, bool, str]:
    """Resolve (api_key, base_url, use_copilot_headers, model)."""
    env_model = os.getenv("OPENAI_MODEL", "")
    copilot = _copilot_token()

    # Only treat a setting as configured when it is a real, non-empty string.
    # Guards against runtime mocking (MagicMock) and None/non-string values.
    def _real(value: Any) -> str:
        return value if isinstance(value, str) and value else ""

    llm_base = _real(settings.llm_base_url)
    llm_key = _real(settings.llm_api_key)
    openai_key = _real(settings.openai_api_key)
    base = llm_base

    # 1) Explicit Copilot endpoint (LLM_BASE_URL points at Copilot).
    if "githubcopilot" in base or "models.github" in base:
        key = llm_key or copilot or ""
        if key:
            return key, base, True, env_model or "gpt-4o"

    # 2) A saved Copilot token — free, reuses opencode's auth. Preferred over
    #    a paid key when no paid/custom key is configured (e.g. key exhausted).
    if copilot and not llm_key and not openai_key:
        return copilot, _COPILOT_BASE_URL, True, env_model or "gpt-4o"

    # 3) Custom OpenAI-compatible endpoint.
    if llm_key:
        return (
            llm_key,
            base or "https://api.openai.com/v1",
            False,
            env_model or "gpt-4o-mini",
        )

    # 4) Paid OpenAI.
    if openai_key:
        return (
            openai_key,
            "https://api.openai.com/v1",
            False,
            env_model or "gpt-4o-mini",
        )

    return "", "", False, env_model or "gpt-4o-mini"


def _is_retryable_llm_error(exception: BaseException) -> bool:
    """
    Determine whether an LLM provider error is retryable.

    Permanent failures (insufficient quota, auth errors, invalid key)
    are NOT retried — they fail immediately so the system can fall back
    to deterministic heuristics without wasting time.

    Transient failures (rate limits, server errors, network issues)
    ARE retried with backoff.
    """
    from openai import APIStatusError, AuthenticationError, RateLimitError

    if isinstance(exception, AuthenticationError):
        return False

    if isinstance(exception, RateLimitError):
        msg = str(exception).lower()
        body = getattr(exception, "body", None)
        body_str = str(body).lower() if body else ""
        # insufficient_quota is permanent — do not retry
        if "insufficient_quota" in msg or "insufficient_quota" in body_str:
            return False
        return True  # transient rate limit — retry

    if isinstance(exception, APIStatusError):
        status = getattr(exception.response, "status_code", 0)
        # 4xx client errors (except 429 handled above) are permanent
        if 400 <= status < 500:
            return False
        # 5xx server errors are transient
        return True

    # Network errors, timeouts, connection errors — retry
    return True


@dataclass
class LLMUsage:
    """Tracks token usage and cost for a single LLM call."""

    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0


@dataclass
class LLMResult:
    """Result of an LLM completion call."""

    text: str
    usage: LLMUsage = field(default_factory=lambda: LLMUsage(model="unknown"))
    raw_response: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Cost estimation (per 1K tokens, as of 2024 pricing)
# ---------------------------------------------------------------------------

_OPENAI_COSTS: dict[str, dict[str, float]] = {
    "gpt-4o-mini": {"input": 0.000150, "output": 0.000600},
    "gpt-4o": {"input": 0.003000, "output": 0.012000},
    "gpt-4-turbo": {"input": 0.003000, "output": 0.012000},
    "gpt-3.5-turbo": {"input": 0.000500, "output": 0.001500},
}


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate the cost of an OpenAI API call in USD."""
    pricing = _OPENAI_COSTS.get(model)
    if pricing is None:
        return 0.0
    return (
        (input_tokens / 1000) * pricing["input"]
        + (output_tokens / 1000) * pricing["output"]
    )


# ---------------------------------------------------------------------------
# OpenAI backend
# ---------------------------------------------------------------------------

class _OpenAIClient:
    """Thin wrapper around the OpenAI client for chat completions."""

    def __init__(self) -> None:
        api_key, base_url, use_copilot, model = _provider_config()
        if not api_key:
            raise RuntimeError("No LLM API key is configured")

        # Import here so the module can be imported without openai installed
        from openai import OpenAI

        headers = dict(_COPILOT_HEADERS) if use_copilot else None
        self._client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            default_headers=headers,
        )
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception(_is_retryable_llm_error),
        reraise=True,
    )
    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4000,
    ) -> LLMResult:
        """Send a chat completion request to OpenAI."""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        choice = response.choices[0]
        text = choice.message.content or ""

        usage = response.usage
        input_tokens = usage.prompt_tokens if usage else 0
        output_tokens = usage.completion_tokens if usage else 0

        return LLMResult(
            text=text,
            usage=LLMUsage(
                model=self._model,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost=_estimate_cost(self._model, input_tokens, output_tokens),
            ),
            raw_response={
                "model": response.model,
                "id": response.id,
            },
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception(_is_retryable_llm_error),
        reraise=True,
    )
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        response = self._client.embeddings.create(
            model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            input=texts,
        )
        return [item.embedding for item in response.data]


# ---------------------------------------------------------------------------
# Deterministic fallback (no API key required)
# ---------------------------------------------------------------------------

class _DeterministicClient:
    """
    Fallback LLM client that uses deterministic heuristics.

    This is NOT a mock — it produces real, useful output (summaries,
    keyword extraction, basic classification) without any API calls.
    It exists so the system is fully functional without an API key,
    and so tests can run without spending money.
    """

    def __init__(self) -> None:
        self._model = "deterministic-fallback"

    @property
    def model(self) -> str:
        return self._model

    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 4000,
    ) -> LLMResult:
        """Produce a deterministic response based on the last user message."""
        # Find the last user message
        user_text = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                user_text = msg.get("content", "")
                break

        # Try to parse JSON from the response if the prompt asks for it
        text = self._deterministic_response(user_text)

        return LLMResult(
            text=text,
            usage=LLMUsage(
                model=self._model,
                input_tokens=len(user_text.split()),
                output_tokens=len(text.split()),
                cost=0.0,
            ),
        )

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Produce deterministic embeddings using TF-IDF-like hashing."""
        import hashlib

        embeddings: list[list[float]] = []
        for text in texts:
            # Simple deterministic embedding: hash-based vector
            # This is not semantically meaningful but is deterministic
            # and allows vector search to function without an API key.
            tokens = text.lower().split()
            # Match the real embedding model's dimension (EMBEDDING_MODEL_DIM)
            # so fallback embeddings fit the same DB vector column.
            vector = [0.0] * EMBEDDING_MODEL_DIM

            for token in tokens:
                h = hashlib.sha256(token.encode()).digest()
                for i in range(EMBEDDING_MODEL_DIM):
                    byte_idx = i // 8
                    bit_idx = i % 8
                    if byte_idx < len(h):
                        vector[i] += (
                            1.0 if (h[byte_idx] >> bit_idx) & 1 else -1.0
                        )

            # Normalize
            norm = sum(v * v for v in vector) ** 0.5
            if norm > 0:
                vector = [v / norm for v in vector]

            embeddings.append(vector)

        return embeddings

    def _deterministic_response(self, user_text: str) -> str:
        """Generate a deterministic response to a user prompt."""
        # If the prompt asks for JSON, try to produce valid JSON
        if "json" in user_text.lower() and "{" in user_text:
            return self._try_json_response(user_text)

        # Otherwise, produce a summary-like response
        return self._summarize(user_text)

    def _try_json_response(self, user_text: str) -> str:
        """Attempt to produce a JSON response from a structured prompt."""
        # Extract key phrases
        lines = user_text.strip().split("\n")
        text_content = "\n".join(lines)

        # Simple heuristic: if the prompt mentions "summary", "word_count", etc.
        result: dict[str, Any] = {}

        if "summary" in text_content.lower():
            result["summary"] = self._summarize(text_content)

        if "word_count" in text_content.lower():
            result["word_count"] = len(text_content.split())

        if "character_count" in text_content.lower():
            result["character_count"] = len(text_content)

        if "sentence_count" in text_content.lower():
            import re
            sentences = [s for s in re.split(r"[.!?]+", text_content) if s.strip()]
            result["sentence_count"] = len(sentences)

        if "claims" in text_content.lower() or "evidence" in text_content.lower():
            result["claims"] = self._extract_claims(text_content)

        if "deliverable" in text_content.lower() or "register" in text_content.lower():
            result["deliverable"] = self._generate_deliverable(text_content)

        if not result:
            # Default: return the text as-is
            result = {"text": text_content[:500]}

        return json.dumps(result)

    def _summarize(self, text: str) -> str:
        """Produce a simple summary (first sentence or first N words)."""
        import re

        sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
        if sentences:
            return sentences[0]
        return text[:200]

    def _extract_claims(self, text: str) -> list[dict[str, Any]]:
        """Extract simple claim-like statements from text."""
        import re

        # Look for "X is Y" or "X: Y" patterns
        claims: list[dict[str, Any]] = []
        lines = text.strip().split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Try "subject is value" pattern
            match = re.match(r"^(.+?)\s+is\s+(.+)$", line, re.IGNORECASE)
            if match:
                claims.append({
                    "subject": match.group(1).strip(),
                    "value": match.group(2).strip(),
                    "excerpt": line,
                })
                continue

            # Try "subject: value" pattern
            match = re.match(r"^(.+?):\s*(.+)$", line)
            if match:
                claims.append({
                    "subject": match.group(1).strip(),
                    "value": match.group(2).strip(),
                    "excerpt": line,
                })
                continue

        if not claims:
            # Fall back to sentence-level claims
            sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
            for sentence in sentences[:5]:
                claims.append({
                    "subject": "document",
                    "value": sentence,
                    "excerpt": sentence,
                })

        return claims

    def _generate_deliverable(self, text: str) -> str:
        """Generate a simple deliverable from text."""
        import re

        sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
        summary = sentences[0] if sentences else text[:200]

        return f"## Document Summary\n\n{summary}\n\n## Key Points\n\n" + \
               "\n".join(f"- {s}" for s in sentences[1:5])


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_llm_client() -> _OpenAIClient | _DeterministicClient:
    """
    Return an LLM client.

    Uses OpenAI when OPENAI_API_KEY is set, a custom OpenAI-compatible
    endpoint when LLM_API_KEY is set, or GitHub Copilot (via the token
    opencode already stores) as a free fallback. Otherwise returns a
    deterministic client that requires no API key.
    """
    if is_llm_available():
        _, _, use_copilot, model = _provider_config()
        if use_copilot:
            source = "GitHub Copilot (via opencode token)"
        elif settings.llm_api_key:
            source = f"custom endpoint ({settings.llm_base_url or 'https://api.openai.com/v1'})"
        else:
            source = "OpenAI"
        logger.info("Using LLM backend (%s, model: %s)", source, model)
        return _OpenAIClient()

    logger.info("No LLM backend configured; using deterministic fallback")
    return _DeterministicClient()


def is_llm_available() -> bool:
    """Check whether a real LLM backend is configured."""
    return (
        bool(settings.openai_api_key)
        or bool(settings.llm_api_key)
        or bool(_copilot_token())
    )
