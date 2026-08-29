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
import re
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


# Phrases that signal a DAILY token budget has been exhausted, e.g. Groq's
# "Rate limit reached for model `x` on tokens per day (TPD): Limit ...",
# "you exceeded your current daily usage limits", or "tokens per day".
# Unlike a transient per-minute/second rate limit, an exhausted daily quota
# will NOT recover within a retry window, so retrying is wasted work — the
# caller should fall back to deterministic generation immediately.
_DAILY_LIMIT_HINTS = (
    "tokens per day",
    "tokens/day",
    "per day",
    "daily limit",
    "daily token",
    "daily usage",
    "per-day",
    "(tpd)",
)

# Phrases that indicate a genuinely transient rate limit (per-minute/second/
# per-request), which retries with backoff CAN resolve.
_TRANSIENT_LIMIT_HINTS = (
    "per min",
    "per minute",
    "/min",
    "(tpm)",
    "(rpm)",
    "per second",
    "per request",
)


def _is_daily_quota_exhausted(message: str) -> bool:
    """True when an error message indicates a daily (TPD) token budget has been
    exhausted, as opposed to a transient per-minute rate limit."""
    lowered = message.lower()
    if "daily" in lowered or "per day" in lowered or "tokens per day" in lowered:
        # Never misclassify a transient per-minute/per-second limit as daily.
        if any(hint in lowered for hint in _TRANSIENT_LIMIT_HINTS):
            return False
        return True
    return any(hint in lowered for hint in _DAILY_LIMIT_HINTS)


def _is_retryable_llm_error(exception: BaseException) -> bool:
    """
    Determine whether an LLM provider error is retryable.

    Permanent failures (insufficient quota, daily token-budget exhaustion,
    auth errors, invalid key) are NOT retried — they fail immediately so the
    system can fall back to deterministic heuristics without wasting time.

    Transient failures (per-minute rate limits, server errors, network
    issues) ARE retried with backoff.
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
            logger.warning(
                "LLM provider quota is exhausted (insufficient_quota); "
                "using deterministic fallback"
            )
            return False
        # A daily (TPD) token budget that is exhausted will not recover within
        # a retry window — surface it clearly and fall back instead of hammering
        # the provider with redundant retries.
        if _is_daily_quota_exhausted(msg) or _is_daily_quota_exhausted(body_str):
            logger.warning(
                "LLM provider rate limit exhausted (daily token quota / TPD); "
                "using deterministic fallback"
            )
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


# ---------------------------------------------------------------------------
# Report output sanitization
#
# LLM-delivered reports occasionally leak the model's internal reasoning or
# drafting scaffolding (e.g. " thinking ...  response", brainstorming
# outlines, meta-process headings). These are stripped from the final,
# user-facing deliverable while legitimate Markdown (headings, findings,
# evidence markers, tables) is preserved.
# ---------------------------------------------------------------------------

# Exact, anchored phrases that mark internal meta-process sections rather than
# real report content. Because they are anchored (full match on the heading),
# legitimate report headings that merely contain e.g. "verification" as a
# small part of a longer title ("Verification of Claims") are NOT removed.
_META_HEADING_RE = re.compile(
    r"^(?:analyze user input"
    r"|deconstruct requirements(?:\s*[&/]\s*map to input)?"
    r"|draft\s*[-–]\s*section\s*[-–]?\s*by\s*section"
    r"|self[- ]correction(?:\s*/\s*verification)?"
    r"|output generation"
    r"|final\s*checks?"
    r"|final\s+output\s+generation"
    r"|ready"
    r")$",
    re.IGNORECASE,
)

_REASONING_OPEN = re.compile(
    r"^\s*(?:<|\[)?(?:thinking|reasoning|scratchpad|"
    r"chain[- ]of[- ]thought|draft)(?:>|\])?\s*[:.]?\s*$",
    re.IGNORECASE,
)
_REASONING_CLOSE = re.compile(
    r"^\s*(?:</|\[/)?(?:thinking|reasoning|scratchpad|"
    r"chain[- ]of[- ]thought|draft|response)(?:>|\])?\s*[:.]?\s*$",
    re.IGNORECASE,
)

_REASONING_TAG = re.compile(
    r"^\s*(?:<|\[|</|\[/)?(?:thinking|reasoning|scratchpad|"
    r"chain[- ]of[- ]thought|draft|response)(?:>|\])?\s*:?\s*$",
    re.IGNORECASE,
)

# A self-contained single-line reasoning wrapper, e.g.
# "thinking: draft the report...  response" or
# "planning... <scratchpad>...</scratchpad>". Only matched when a line BOTH
# opens with a reasoning tag AND closes with one, so ordinary report prose
# (even sentences containing "thinking") is never removed.
_REASONING_INLINE_RE = re.compile(
    r"^\s*(?:<|\[)?(?:thinking|reasoning|scratchpad|"
    r"chain[- ]of[- ]thought)[\s:,.>-].*"
    r"(?:</|\[/)?response(?:>|\])?\s*$",
    re.IGNORECASE | re.DOTALL,
)

# Introspective self-eval commentary the model sometimes appends/prepends,
# e.g. "*Wait, let me check the Evidence Register format.* ..." or
# "*Result looks solid.*". Matched against the start of a line so legitimate
# report sentences are left intact.
_INTROSPECT_RE = re.compile(
    r"^(?:\s*\*\s*)?(?:"
    r"(?:wait|ok|hmm|so|now)[,!.]?\s+let\s+me\s+(?:check|verify|re-?check|review|confirm)"
    r"|(?:result|output|draft|draft table|table)\s+looks?\s+(?:solid|good|correct|right|fine|clean)"
    r"|this\s+(?:looks|seems|is|matches)\s+(?:solid|good|correct|right|fine|consistent|clean|on\s+track)"
    r"|matches\s+all\s+constraints"
    r"|final\s+output\s+generation"
    r"|proceed\s+to\s+generate"
    r")",
    re.IGNORECASE,
)


# Exact self-review / self-audit headings a model sometimes APPENDS after the
# finished report (e.g. "Final Review:", "Output Review:", "Self-Correction
# Checklist"). These are anchored compound phrases so a legitimate report
# heading that merely CONTAINS "verification" or "review" (e.g. "Verification
# of Claims", "Peer Review Summary") is never removed.
_SELF_REVIEW_HEADING_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:[*\-+>]\s*)?(?:"
    r"final[\s-]*!?review|final\s+checks?|final\s+checklist|final\s+self[\s-]review|"
    r"output[\s-]review|output\s+checks?|self[\s-]review|self[\s-]assessment|"
    r"quality\s+(?:review|check|audit)|review\s+checklist|final\s+quality\s+check|"
    r"final\s+verification\s+checklist|"
    r"draft[\s-]checklist|output\s+verification|response\s+verification|"
    r"verification\s+checklist"
    r")\s*:?\s*$",
    re.IGNORECASE,
)

# Self-audit Q&A checklist lines such as "Does it start with #? Yes." or
# "*Are meta-comments? No.*". Applied only to a trailing run so legitimate
# report sentences are never stripped.
_CHKLIST_RE = re.compile(
    r"^\s*(?:[*\-+>]\s*|\d+[.)]\s*)?\*?\s*(?:does|is|are|was|were|did|has|have|"
    r"can|should|will|would|must)\b.*\?\s*(?:yes|no|true|false|n/?a)[.!]?\s*\*?\s*$",
    re.IGNORECASE,
)


# A fenced-code delimiter line such as ``` or ~~~ (optionally carrying a
# language tag on the opening line). LLM providers occasionally wrap the ENTIRE
# deliverable in a markdown code fence; the report itself is Markdown, not code,
# so these wrapper lines must be removed or the renderer shows the raw report
# (with ``| ... |`` pipes / ``** ... **``) instead of a formatted deliverable.
_FENCE_RE = re.compile(r"^\s*(?:```+|~~~+)\s*[a-zA-Z0-9_\-+#.]*\s*$")

# A stray inline HTML tag the model occasionally leaks into a deliverable
# (e.g. a spurious ``</track>`` or ``<track>``). Markdown never uses such tags,
# so removing them is safe and prevents raw ``<...>`` text from showing in the
# rendered report.
_HTML_TAG_RE = re.compile(r"</?[a-zA-Z][a-zA-Z0-9]*[^>]*>")

# Structural post-report / drafting-section markers: standalone lines
# (optionally prefixed with markdown heading / bullet / bold markers and a
# trailing colon) that label internal drafting/validation stages the model
# sometimes appends AFTER the finished report (e.g. "Review against
# Constraints:", "Final Polish:", "Resulting Output:"). These are matched only
# as whole-line SECTION markers and only in structural context (after the
# report) — a legitimate report heading that merely CONTAINS these words as a
# small part of a longer title (e.g. "Verification of Claims") is never touched.
_META_SECTION_RE = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:[*\-+>]\s*)?\**\s*(?:"
    r"review\s+against\s+constraints?"
    r"|verification\s+against\s+constraints?"
    r"|check\s+against\s+constraints?"
    r"|verify\s+against\s+constraints?"
    r"|constraint\s+checks?"
    r"|constraint\s+verification"
    r"|final\s+polish"
    r"|final\s+sanity\s+checks?"
    r"|final\s+checks?"
    r"|final\s+review"
    r"|final\s+quality\s+checks?"
    r"|quality\s+checks?"
    r"|self[\s-]*correction(?:\s*/?\s*verification)?"
    r"|self[\s-]review"
    r"|self[\s-]assessment"
    r"|output\s+generation"
    r"|final\s+output(?:\s+generation)?"
    r"|resulting?\s+output"
    r"|prompt\s+verification"
    r"|response\s+verification"
    r"|output\s+verification"
    r"|validation(?:\s+(?:check|steps?))?"
    r"|sanity\s+checks?"
    r"|ready"
    r"|proceed"
    r")\s*:?\s*$",
    re.IGNORECASE,
)

# Trailing evaluative / self-confirmation PROSE (not a heading) that the model
# emits after the report, e.g. "The draft looks solid.", "It meets all
# constraints.", "Everything looks good.", "Ready.", "Proceeds." Only treated
# as a report terminator in the structural trailing context after the report
# body, never globally.
_TRAILING_EVAL_RE = re.compile(
    r"^\s*(?:[*\-+>]\s*)?\**\s*(?:"
    r"the\s+draft\s+(?:looks?|is)\s+\w+"
    r"|(?:this\s+)?(?:draft|output|result|table)\s+looks?\s+\w+"
    r"|(?:it|this|that)\s+(?:\w+\s+)*(?:looks?|seems?)\s+(?:good|solid|fine|clean|correct|great)"
    r"|(?:it|this|that)\s+(?:\w+\s+)*meets?\s+all\s+(?:the\s+)?(?:constraints|requirements)"
    r"|(?:it|this|that)\s+(?:\w+\s+)*matches?\s+all\s+(?:the\s+)?(?:constraints|requirements)"
    r"|everything\s+looks?\s+(?:good|solid|fine|clean|correct)"
    r"|all\s+(?:the\s+)?(?:constraints|requirements)\s+(?:are|were|is|was)?\s*(?:met|satisfied|fulfilled|satisfy|fulfil)"
    r"|matches?\s+all\s+(?:the\s+)?(?:constraints|requirements)"
    r"|ready"
    r"|proceeds?"
    r")\s*[.!]?\s*$",
    re.IGNORECASE,
)


def _heading_level(line: str) -> int | None:
    m = re.match(r"^(#{1,6})\s+", line)
    return len(m.group(1)) if m else None


def _meta_heading_text(line: str) -> str | None:
    """Return the heading phrase if ``line`` is a (possibly `## ` prefixed) meta heading."""
    s = line.strip()
    s = re.sub(r"^#{1,6}\s*", "", s).strip().strip(": ")
    if not s or len(s) > 60:
        return None
    if not _META_HEADING_RE.fullmatch(s):
        return None
    return s


def _strip_reasoning_blocks(text: str) -> str:
    """Remove explicit reasoning wrapper blocks (thinking/response etc.).

    Handles multi-line reasoning regions (`` thinking ...  response``),
    single-line inline wrappers (``thinking: ...  response``), and stray
    tag lines. If a reasoning block is never closed, only the reasoning
    preamble is dropped — the actual report (from its ``# title`` onward) is
    always preserved so an unclosed wrapper can never delete the deliverable.
    """
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if _REASONING_INLINE_RE.match(line):
            i += 1
            continue
        if _REASONING_OPEN.match(line):
            # Consume the reasoning region up to its matching close tag.
            start = i
            depth = 1
            i += 1
            while i < len(lines) and depth > 0:
                if _REASONING_OPEN.match(lines[i]):
                    depth += 1
                elif _REASONING_CLOSE.match(lines[i]):
                    depth -= 1
                i += 1
            closed = depth == 0
            if closed:
                continue  # whole block dropped
            # Unclosed: never delete the report. Drop only the reasoning
            # preamble, keeping from the first real report title onward.
            for j in range(start + 1, len(lines)):
                if _title_norm(lines[j]) is not None:
                    out.extend(lines[j:])
                    i = len(lines)
                    break
            else:
                i = len(lines)  # no title -> all of it is reasoning
            continue
        # Drop stray reasoning-tag lines (e.g. a lone closing " response").
        if _REASONING_TAG.match(line):
            i += 1
            continue
        out.append(line)
        i += 1
    return "\n".join(out)


def _drop_leading_meta_preamble(text: str) -> str:
    """
    Drop a purely meta reasoning/drafting preamble that precedes the actual
    report (everything before the first real, non-meta report heading) — but
    only when the text actually starts with meta/reasoning content (so a
    legitimate prologue is never eaten).
    """
    lines = text.split("\n")
    # First real report heading (a heading that is NOT a meta-process heading).
    start: int | None = None
    for idx, ln in enumerate(lines):
        if _heading_level(ln) is not None and _meta_heading_text(ln) is None:
            start = idx
            break
    if start is None:
        return text
    # First non-blank line before that heading.
    first_content = next(
        (i for i, ln in enumerate(lines[:start]) if ln.strip()),
        None,
    )
    if first_content is None:
        return text
    starter = lines[first_content].strip()
    if (
        _REASONING_TAG.match(starter)
        or _meta_heading_text(starter) is not None
        or _INTROSPECT_RE.match(starter)
    ):
        return "\n".join(lines[start:])
    return text


def _crop_intro_meta(text: str) -> str:
    """Structural REPORT START: discard any pre-report drafting/reasoning
    preamble and begin the deliverable at its first real heading.

    The first heading that is NOT an internal meta/drafting marker (see
    ``_META_SECTION_RE`` / ``_meta_heading_text``) is treated as the start of
    the user-facing report; everything before it — reasoning, "Analyze User
    Input", "Draft", "Final Sanity Check", plain prose — is dropped. A clean
    report that begins directly with its ``# title`` is left untouched.
    """
    lines = text.split("\n")
    start: int | None = None
    for idx, line in enumerate(lines):
        if _heading_level(line) is None:
            continue
        stripped = line.strip()
        heading = re.sub(r"^#{1,6}\s*", "", stripped).strip().strip(": ")
        if not heading:
            continue  # a heading that carries no text -> not the report start
        if (
            _meta_heading_text(line) is not None
            or _META_SECTION_RE.match(line)
            or _TRAILING_EVAL_RE.match(line)
        ):
            continue  # still pre-report drafting/meta -> keep scanning
        start = idx
        break
    if start is None:
        return text
    return "\n".join(lines[start:]).strip("\n")


def _crop_trailing_meta(text: str) -> str:
    """Structural REPORT END: truncate the deliverable at the first internal
    drafting/validation marker that appears AFTER the report body.

    Once a real ``# title`` has been seen, any later line that is an obvious
    internal drafting/validation section heading (``_META_SECTION_RE``) or a
    trailing evaluative confirmation line (``_TRAILING_EVAL_RE``) marks the end
    of the user-facing report. Everything from that line onward (constraint
    checks, final polish, "Resulting Output:", self-review prose, duplicated
    reports) is internal LLM commentary and is dropped.

    Legitimate report content — headings, findings, tables, evidence markers —
    that does not match these anchored whole-line markers is preserved.
    """
    lines = text.split("\n")
    end = len(lines)
    title_seen = False
    for idx, line in enumerate(lines):
        if _title_norm(line) is not None:
            title_seen = True
            continue
        if not title_seen:
            continue
        s = line.strip()
        if not s:
            continue
        if _META_SECTION_RE.match(s) or _TRAILING_EVAL_RE.match(s):
            end = idx
            break
    return "\n".join(lines[:end]).rstrip()


def _make_table_delimiter(cols: int) -> str:
    """Build a standard GFM delimiter row, e.g. ``| --- | --- | --- |``."""
    return "| " + " | ".join(["---"] * max(1, cols)) + " |"


def _is_tab_separated(line: str) -> bool:
    """True when a line is tab-delimited into >= 2 non-empty fields."""
    return "\t" in line and len([c for c in line.split("\t") if c.strip()]) >= 2


def _normalize_tab_tables(text: str) -> str:
    """
    Convert contiguous tab-separated (TSV) blocks — which the LLM sometimes
    emits for the Evidence Register — into valid GFM pipe tables.

    A block counts as a table when it contains at least two non-blank lines
    that are each tab-separated into >= 2 fields. Paragraph prose almost never
    matches, so real tables are converted without corrupting narrative text.
    """
    lines = text.split("\n")
    n = len(lines)
    out: list[str] = []
    i = 0
    while i < n:
        if _is_tab_separated(lines[i]):
            # Collect the contiguous tab-separated block.
            j = i
            block: list[str] = []
            while j < n and lines[j].strip() and _is_tab_separated(lines[j]):
                block.append(lines[j])
                j += 1
            if len(block) >= 2:
                headers = _split_table_cells("| " + " | ".join(block[0].split("\t")) + " |")
                rows = [
                    _split_table_cells("| " + " | ".join(r.split("\t")) + " |")
                    for r in block[1:]
                ]
                out.append("| " + " | ".join(headers) + " |")
                out.append(_make_table_delimiter(len(headers)))
                for row in rows:
                    out.append("| " + " | ".join(row) + " |")
                i = j
                continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def _repair_markdown_tables(text: str) -> str:
    """
    Normalize GFM tables so the frontend renderer recognizes them.

    A Markdown table needs: a header row, then a delimiter row (e.g.
    |---|---|) of the SAME column count, then body rows. LLM output
    sometimes omits the delimiter, emits uneven columns, or uses
    tab-separated (TSV) rows, which makes the renderer collapse the header
    into one cell. We first normalize TSV blocks into pipe tables, then
    insert a delimiter that matches the header's column count whenever a
    table header is directly followed by a body row (no delimiter in
    between).
    """
    text = _normalize_tab_tables(text)
    lines = text.split("\n")
    n = len(lines)
    out: list[str] = []
    i = 0
    while i < n:
        line = lines[i]
        if _is_table_like(line) and not _is_table_delimiter(line):
            header_cols = len(_split_table_cells(line))
            j = i + 1
            while j < n and not lines[j].strip():
                j += 1
            nxt = lines[j] if j < n else ""
            if _is_table_like(nxt) or _is_table_delimiter(nxt):
                # A table block starts at line i. Emit the header plus a
                # canonical delimiter matching the header's column count, then
                # emit the body rows verbatim (never re-treat them as headers).
                # The delimiter is ALWAYS rebuilt so column alignment/width
                # variants (plain "---", ":---", ":---:", stray widths) resolve
                # to one consistent row the renderer recognizes.
                block = [line, _make_table_delimiter(header_cols)]
                if _is_table_delimiter(nxt):
                    i = j + 1  # skip the original delimiter row
                else:
                    i = j  # header consumed, body rows start at j
                while i < n and _is_table_like(lines[i]) and not _is_table_delimiter(lines[i]):
                    block.append(lines[i])
                    i += 1
                out.extend(block)
                continue
        out.append(line)
        i += 1
    return "\n".join(out)


def _remove_meta_headings(text: str) -> str:
    """Drop exact meta-process heading AND instruction lines/paragraphs."""
    _META_PARA_RE = re.compile(
        # Optional markdown bullet/asterisk/blockquote marker, then the meta
        # keyword. Covers e.g. "*Self-Correction on Evidence Register:* ...",
        # "**Ready:**", "Final checks:", "Deconstruct requirements..." etc.
        r"^\s*(?:[*\-+>#]\s*)*\*\*?\s*"
        r"(?:final\s+output\s+generation|output\s+generation|final\s+checks?|"
        r"ready|self[\s-]correction(?:\s*/\s*verification)?|"
        r"deconstruct\s+requirements|analyze\s+user\s+input|"
        r"draft[\s-]section[\s-]by[\s-]section)"
        r"(?:[\s:,.;-]|$)",
        re.IGNORECASE,
    )
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            out.append(lines[i])
            i += 1
            continue
        if _meta_heading_text(lines[i]) is not None:
            i += 1
            continue
        # Drop meta-instruction paragraphs such as
        # "Final Output Generation: (Proceed to generate exactly the text above)."
        # or a self-correction note spanning multiple sentences, e.g.
        # "*Self-Correction on Evidence Register:* The prompt asks... . The
        #  register should map Evidence 1 to the findings."
        if _META_PARA_RE.match(stripped):
            # Consume the whole paragraph (until the next blank line).
            i += 1
            while i < len(lines) and lines[i].strip():
                i += 1
            continue
        # Drop introspective self-eval lines, e.g. "*Result looks solid.*".
        if _INTROSPECT_RE.match(lines[i]) or _INTROSPECT_RE.match(stripped):
            i += 1
            continue
        out.append(lines[i])
        i += 1
    return "\n".join(out)


def _title_norm(line: str) -> str | None:
    """Normalized (lowercased) report title text for a heading line, or None."""
    lvl = _heading_level(line)
    if lvl is None or lvl != 1:
        return None
    norm = re.sub(r"^#{1,6}\s*", "", line).strip().lower()
    return norm or None


def _strip_trailing_self_review(text: str) -> str:
    """
    Remove a self-review / self-audit block the model appends AFTER the final
    report (e.g. "Final Review:" followed by a "Does it start with #? Yes."
    checklist, and any duplicated report that trails it).

    A block counts as self-review only when its exact heading matches
    ``_SELF_REVIEW_HEADING_RE`` (anchored compound phrases) AND a real
    ``# title`` report already appeared earlier in the text — so a legitimate
    report that merely contains "review"/"verification" as part of a longer
    heading is never touched.
    """
    lines = text.split("\n")
    title_before = False
    for idx, line in enumerate(lines):
        if _title_norm(line) is not None:
            title_before = True
            continue
        if title_before and _SELF_REVIEW_HEADING_RE.match(line.strip()):
            # Drop this heading and everything after it (checklist, duplicate,
            # stray structure). Only the real report remains.
            return "\n".join(lines[:idx]).rstrip()
    return text


def _strip_trailing_checklist(text: str) -> str:
    """
    Drop a trailing run of self-audit checklist Q&A lines (allowing blank
    lines between) even when they lack an explicit heading. Deferred until
    every real report heading has been preserved, so only genuine trailing
    commentary is removed. Even a single trailing self-check line (e.g.
    "Does the output start with #? Yes.") is removed, since that pattern is
    never part of a real deliverable.
    """
    lines = text.split("\n")
    end = len(lines)
    removed = 0
    # Walk backwards: collect a suffix made of blank lines and checklist lines.
    while end > 0:
        j = end
        while j > 0 and not lines[j - 1].strip():
            j -= 1
        if j == 0:
            break
        if _CHKLIST_RE.match(lines[j - 1]):
            removed += 1
            end = j - 1
        else:
            break
    if removed >= 1 and end <= len(lines) - 1:
        return "\n".join(lines[:end]).rstrip()
    return text


def _strip_duplicate_report(text: str) -> str:
    """
    Collapse a duplicated report: when the exact ``# title`` re-appears later,
    truncate at the first repeat so only ONE report is delivered.
    """
    lines = text.split("\n")
    title_lineno: int | None = None
    title_norm: str | None = None
    for idx, line in enumerate(lines):
        norm = _title_norm(line)
        if norm is not None:
            title_lineno = idx
            title_norm = norm
            break
    if title_lineno is None or not title_norm:
        return text
    for idx in range(title_lineno + 1, len(lines)):
        ln = lines[idx]
        # Match a re-stated title: as a `# heading`, or a bare line that
        # normalizes to the same title (a repeated report).
        norm = _title_norm(ln)
        if (norm is not None and norm == title_norm) or (
            ln.strip().lower() == title_norm
        ):
            return "\n".join(lines[:idx]).rstrip()
    return text


def _strip_html_tags(text: str) -> str:
    """Remove stray inline HTML tags (e.g. a spurious ``</track>`` or
    ``<track>``) the model occasionally leaks into a deliverable.

    Markdown never uses raw HTML tags, so dropping them is safe and keeps the
    rendered report clean instead of showing literal ``<...>`` text.
    """
    return _HTML_TAG_RE.sub("", text)


def _strip_code_fences(text: str) -> str:
    """Remove fenced-code delimiter lines the LLM sometimes wraps the whole
    report in (```` ``` ```` ... ```` ``` ```` / ``~~~ ... ~~~``).

    The deliverable is Markdown, not code. A fence wrapper (or a stray,
    unbalanced fence line) would otherwise make the renderer show the report —
    or a trailing empty code box — as raw text instead of a formatted
    deliverable. Removing the delimiter lines unwraps the inner Markdown so
    headings, lists, and tables render normally.
    """
    lines = text.split("\n")
    out: list[str] = []
    for line in lines:
        if _FENCE_RE.match(line):
            continue
        out.append(line)
    return "\n".join(out)


def _split_table_cells(line: str) -> list[str]:
    s = line.strip()
    if not s.startswith("|"):
        s = "|" + s
    if not s.endswith("|"):
        s = s + "|"
    inner = s[1:-1]
    cells: list[str] = []
    buf: list[str] = []
    esc = False
    for ch in inner:
        if esc:
            buf.append(ch)
            esc = False
        elif ch == "\\":
            buf.append(ch)
            esc = True
        elif ch == "|":
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    cells.append("".join(buf).strip())
    return cells


def _is_table_like(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|") or not s.endswith("|"):
        return False
    return len(_split_table_cells(s)) >= 2


def _is_table_delimiter(line: str) -> bool:
    s = line.strip()
    if not s.startswith("|") or "|" not in s[1:]:
        return False
    cells = _split_table_cells(s)
    return bool(cells) and all(
        c != "" and all(ch in "-:" for ch in c) for c in cells
    )


def sanitize_llm_report(text: str) -> str:
    """
    Sanitize LLM-generated report text for user-facing delivery.

    Removes:
      - fenced-code wrapper lines (```` ``` ```` / ``~~~``) the model wraps the
        whole report in, so the deliverable renders as Markdown instead of code,
      - explicit reasoning blocks ( thinking/ response, reasoning wrappers),
      - leading "Here's a thinking process" preambles,
      - internal meta-process/drafting headings (output generation, ready,
        deconstruct requirements, self-correction, etc.),
      - trailing self-review / self-audit commentary ("Final Review:",
        checklist Q&A lines) and any duplicated report,
      - stray inline HTML tags (e.g. ``</track>``),

    and structurally bounds the deliverable as a single report artifact:
      - anything before the first real report heading (drafting/reasoning
        preamble) is discarded, and
      - anything after the first post-report drafting/validation marker
        ("Review against Constraints:", "Final Polish:", "Resulting Output:",
        evaluative prose, etc.) is discarded.

    Finally it repairs Markdown tables so the Evidence Register renders as a
    valid table. Legitimate report content — headings, findings, evidence
    markers, tables, explanations — is preserved regardless of vocabulary.
    """
    if not text or not isinstance(text, str) or not text.strip():
        return ""
    cleaned = _strip_code_fences(text)
    cleaned = _strip_reasoning_blocks(cleaned)
    cleaned = _strip_html_tags(cleaned)
    cleaned = _crop_intro_meta(cleaned)
    cleaned = _drop_leading_meta_preamble(cleaned)
    cleaned = _remove_meta_headings(cleaned)
    cleaned = _strip_trailing_self_review(cleaned)
    cleaned = _strip_trailing_checklist(cleaned)
    cleaned = _crop_trailing_meta(cleaned)
    cleaned = _strip_duplicate_report(cleaned)
    cleaned = _repair_markdown_tables(cleaned)
    return cleaned.strip("\n")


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
