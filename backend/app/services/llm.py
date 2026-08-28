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


# Fallback embedding model used when an embedding provider is configured but
# no EMBEDDING_MODEL is supplied. Matches OpenAI's default and the dimension
# the DB vector column is created at (EMBEDDING_MODEL_DIM = 1536).
_EMBEDDING_MODEL_FALLBACK = "text-embedding-3-small"


def _real(value: Any) -> str:
    """Return ``value`` only if it is a non-empty string."""
    return value if isinstance(value, str) and value else ""


def _embedding_provider_config() -> tuple[str, str, str]:
    """
    Resolve (api_key, base_url, model) for the EMBEDDINGS provider.

    Precedence:
      1. Explicit EMBEDDING_API_KEY/EMBEDDING_BASE_URL/EMBEDDING_MODEL.
      2. The chat provider IF it is known to serve OpenAI-compatible text
         embeddings (OpenAI or GitHub Copilot backend).
      3. Otherwise an empty tuple -> embeddings unavailable -> graceful
         fallback (callers degrade instead of failing the run).
    """
    embed_key = _real(settings.embedding_api_key)
    embed_base = _real(settings.embedding_base_url)
    embed_model = _real(settings.embedding_model) or _EMBEDDING_MODEL_FALLBACK

    if embed_key:
        return embed_key, embed_base, embed_model

    # No dedicated embedding key. Reuse the chat provider only if it is an
    # embeddings-capable backend (OpenAI or Copilot). Providers like Groq do
    # NOT serve text embeddings, so embeddings are intentionally unavailable.
    _, base_url, use_copilot, _ = _provider_config()
    if use_copilot:
        return _copilot_token() or "", "https://api.githubcopilot.com", embed_model
    if "groq" in base_url.lower():
        return "", "", ""
    # OpenAI chat base (or empty default) -> OpenAI embeddings.
    openai_key = _real(settings.openai_api_key)
    if openai_key:
        return openai_key, "", embed_model
    return "", "", ""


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
        json_mode: bool = False,
    ) -> LLMResult:
        """Send a chat completion request to OpenAI.

        When ``json_mode`` is True the model is asked (via
        ``response_format``) to return strict JSON, and the response is
        normalized with :func:`parse_json_response`. Providers/models that do
        not support ``response_format`` are retried once without it rather
        than failing.
        """
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **(
                    {"response_format": {"type": "json_object"}}
                    if json_mode
                    else {}
                ),
            )
        except Exception:
            if not json_mode:
                raise
            # JSON mode may be unsupported by this provider/model. Retry the
            # same request without response_format and let the caller's robust
            # parser handle any non-strict output.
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
        embed_key, embed_base, embed_model = _embedding_provider_config()
        if not embed_key:
            raise RuntimeError(
                "No embedding provider is configured. The active chat "
                "provider does not serve text embeddings (e.g. Groq). Set "
                "EMBEDDING_API_KEY/EMBEDDING_BASE_URL/EMBEDDING_MODEL, or use "
                "an embeddings-capable chat provider (OpenAI/Copilot)."
            )

        # A dedicated embedding provider (different endpoint/key/model) is
        # configured - build an embedding-specific client rather than reusing
        # the chat provider's client (which may point at Groq).
        if _real(settings.embedding_api_key):
            import openai as _openai

            client = _openai.OpenAI(
                api_key=embed_key,
                base_url=embed_base or None,
            )
            response = client.embeddings.create(
                model=embed_model or _EMBEDDING_MODEL_FALLBACK,
                input=texts,
            )
            return [item.embedding for item in response.data]

        # Otherwise reuse this chat provider's embeddings endpoint (OpenAI or
        # GitHub Copilot). This path is also what the unit tests exercise.
        response = self._client.embeddings.create(
            model=embed_model or _EMBEDDING_MODEL_FALLBACK,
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
        json_mode: bool = False,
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


def parse_json_response(text: str) -> dict[str, Any] | None:
    """
    Robustly parse a JSON object out of an LLM response.

    Tolerates markdown code fences, surrounding prose, leading/trailing
    whitespace, and trailing commas. Returns ``None`` when no valid JSON
    object can be extracted. Unlike a bare ``json.loads`` this does not
    blindly accept malformed JSON, but it does recover from the common
    failure mode where an instruction-following model wraps output in
    ```json ... ``` fences or appends commentary.
    """
    if not text or not isinstance(text, str):
        return None

    stripped = text.strip()
    # Strip a single markdown code fence block, if present.
    if stripped.startswith("```"):
        # Find the first line and remove it; then strip a trailing fence.
        lines = stripped.split("\n")
        if lines and lines[0].strip().lstrip("`").strip():
            # ````json```` or ```` ``` ```` opener
            stripped = "\n".join(lines[1:])
        else:
            stripped = stripped
        if stripped.rstrip().endswith("```"):
            stripped = stripped.rstrip()[:-3].rstrip()

    # Otherwise, extract the outermost {...} block.
    start = stripped.find("{")
    if start == -1:
        return None
    # Find the matching close brace accounting for nesting.
    depth = 0
    end = -1
    in_string = False
    escape = False
    for i in range(start, len(stripped)):
        ch = stripped[i]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = i
                break
    if end == -1:
        return None

    candidate = stripped[start : end + 1]
    try:
        data = json.loads(candidate)
    except (json.JSONDecodeError, ValueError):
        # Retry: strip trailing commas, which some models emit.
        import re

        cleaned = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            data = json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            return None

    if isinstance(data, dict):
        return data
    return None


def embeddings_available() -> bool:
    """
    Check whether a real embeddings backend is configured.

    True when a dedicated EMBEDDING_* provider is configured, or when the
    active chat provider is known to serve OpenAI-compatible text embeddings
    (OpenAI or GitHub Copilot). Providers like Groq that do not serve text
    embeddings report unavailable so callers degrade gracefully.
    """
    api_key, _, _ = _embedding_provider_config()
    return bool(api_key)
