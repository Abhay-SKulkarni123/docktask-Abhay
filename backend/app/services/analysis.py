"""
Document analysis service.

Uses the LLM service for intelligent analysis (summarization, entity
extraction, claim identification). Falls back to deterministic heuristics
when no LLM API key is configured, so the system is always functional.
"""

from __future__ import annotations

import logging
import re

from backend.app.services.llm import get_llm_client, is_llm_available, parse_json_response

logger = logging.getLogger(__name__)


class AnalysisError(Exception):
    pass


def _deterministic_analysis(text: str) -> dict:
    """Deterministic fallback analysis (no API key required)."""
    if not text or not text.strip():
        raise AnalysisError("Document text is empty")

    normalized_text = text.strip()

    sentences = [
        sentence.strip()
        for sentence in re.split(r"[.!?]+", normalized_text)
        if sentence.strip()
    ]

    words = normalized_text.split()

    return {
        "summary": sentences[0] if sentences else normalized_text,
        "word_count": len(words),
        "character_count": len(normalized_text),
        "sentence_count": len(sentences),
    }


def _llm_analysis(text: str) -> dict:
    """LLM-backed analysis using the configured LLM client."""
    if not text or not text.strip():
        raise AnalysisError("Document text is empty")

    client = get_llm_client()

    prompt = f"""
Analyze the following document text and return a JSON object with exactly
these fields:

- "summary": A concise 1-2 sentence summary of the document's main point.
- "word_count": The total number of words in the document.
- "character_count": The total number of characters in the document.
- "sentence_count": The total number of sentences in the document.
- "key_entities": A list of 3-5 key entities (people, organizations, dates,
  amounts, or other important facts) mentioned in the document.
- "claims": A list of factual claims found in the document, each as an object
  with "subject", "value", and "excerpt" fields.

Return ONLY valid JSON, nothing else.

Document text:
---
{text[:8000]}
---
"""

    result = client.chat(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise document analysis assistant. "
                    "Always return valid JSON. Never add commentary."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=4000,
        json_mode=True,
    )

    data = parse_json_response(result.text)
    if data is None:
        logger.warning(
            "LLM returned invalid/unparseable JSON, falling back to "
            "deterministic: %r",
            (result.text or "")[:200],
        )
        return _deterministic_analysis(text)

    # Ensure required fields exist
    data.setdefault("summary", _deterministic_analysis(text)["summary"])
    data.setdefault("word_count", len(text.split()))
    data.setdefault("character_count", len(text))
    data.setdefault("sentence_count", len(re.split(r"[.!?]+", text)))

    return data


def analyze_text(text: str) -> dict:
    """
    Analyze document text and return structured results.

    Uses the LLM when an API key is available; otherwise falls back
    to deterministic heuristics.
    """
    if is_llm_available():
        try:
            result = _llm_analysis(text)
            result["degraded"] = False
            return result
        except Exception as exc:
            logger.warning("LLM analysis failed, falling back to deterministic: %s", exc)
            result = _deterministic_analysis(text)
            result["degraded"] = True
            return result

    result = _deterministic_analysis(text)
    result["degraded"] = True
    return result
