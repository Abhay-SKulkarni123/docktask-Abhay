"""
Regression tests for production hardening of the AI pipeline.

Covers:
  1. Grammar/noise-tolerant JSON parsing of LLM output.
  2. Decoupling of embeddings from chat (Groq chat must not break vector
     indexing; a dedicated EMBEDDING_* provider is used when available).
  3. Deliverable generation context/token limiting to stay within provider
     token-rate limits.

These are hermetic: no live API keys, no network calls, no spend.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.app.services import llm
from backend.app.services.llm import (
    _embedding_provider_config,
    embeddings_available,
    parse_json_response,
)


class TestParseJsonResponse:
    def test_plain_json(self) -> None:
        data = parse_json_response('{"summary": "ok", "n": 1}')
        assert data == {"summary": "ok", "n": 1}

    def test_code_fence(self) -> None:
        data = parse_json_response('```json\n{"a": 1}\n```')
        assert data == {"a": 1}

    def test_surrounding_prose(self) -> None:
        data = parse_json_response(
            "Here is your result: {\"x\": \"y\"} and some trailing text."
        )
        assert data == {"x": "y"}

    def test_nested_braces(self) -> None:
        data = parse_json_response('{"a": {"b": [1, 2]}}')
        assert data == {"a": {"b": [1, 2]}}

    def test_trailing_commas_tolerated(self) -> None:
        data = parse_json_response('{"a": 1, "b": 2,}')
        assert data == {"a": 1, "b": 2}

    def test_non_json_returns_none(self) -> None:
        assert parse_json_response("this is not json") is None

    def test_none_input_returns_none(self) -> None:
        assert parse_json_response(None) is None


class TestEmbeddingProviderRouting:
    """Embeddings are decoupled from chat; Groq chat must not break them."""

    @pytest.fixture(autouse=True)
    def _patch_settings(self, monkeypatch):
        self._set = (
            lambda **kw: [
                monkeypatch.setattr(
                    llm.settings,
                    k,
                    kw.get(k, ""),
                )
                for k in (
                    "openai_api_key",
                    "llm_api_key",
                    "llm_base_url",
                    "embedding_api_key",
                    "embedding_base_url",
                    "embedding_model",
                )
            ]
        )

    def test_groq_chat_no_embedding_config_unavailable(self) -> None:
        self._set(
            llm_api_key="gsk_GROQ",
            llm_base_url="https://api.groq.com/openai/v1",
        )
        assert embeddings_available() is False
        assert _embedding_provider_config() == ("", "", "")

    def test_dedicated_embedding_provider_available_with_groq_chat(self) -> None:
        self._set(
            llm_api_key="gsk_GROQ",
            llm_base_url="https://api.groq.com/openai/v1",
            embedding_api_key="sk_EMB",
            embedding_base_url="https://api.openai.com/v1",
            embedding_model="text-embedding-3-small",
        )
        assert embeddings_available() is True
        key, base, model = _embedding_provider_config()
        assert key == "sk_EMB"
        assert base == "https://api.openai.com/v1"
        assert model == "text-embedding-3-small"

    def test_openai_chat_reuses_openai_embeddings(self) -> None:
        self._set(openai_api_key="sk_OPENAI")
        assert embeddings_available() is True
        key, _, model = _embedding_provider_config()
        assert key == "sk_OPENAI"
        assert model

    def test_nothing_configured_unavailable(self) -> None:
        self._set()
        assert embeddings_available() is False


class TestDeliverableContextLimiting:
    def test_evidence_capped_and_max_tokens_bounded(
        self, monkeypatch
    ) -> None:
        from backend.app.services import deliverable_service as ds

        captured: dict = {}

        class FakeClient:
            def chat(self, messages, temperature=0.2, max_tokens=4000):
                captured["max_tokens"] = max_tokens
                captured["prompt"] = messages[-1]["content"]
                return SimpleNamespace(text="# Report\n[EVIDENCE:1]\n[EVIDENCE:2]")

        monkeypatch.setattr(ds, "get_llm_client", lambda: FakeClient())
        monkeypatch.setattr(ds.settings, "deliverable_max_evidence", 3)
        monkeypatch.setattr(ds.settings, "deliverable_max_excerpt_chars", 50)
        monkeypatch.setattr(ds.settings, "deliverable_max_summary_chars", 50)
        monkeypatch.setattr(ds.settings, "deliverable_max_tokens", 500)

        evidence = [
            SimpleNamespace(
                id=i,
                claim=f"Claim number {i} with a fairly long text that must be truncated",
                excerpt="x" * 500,
                document_id=f"doc-{i}",
            )
            for i in range(1, 11)
        ]
        documents = [
            SimpleNamespace(
                filename="a.txt",
                summary="y" * 500,
            ),
            SimpleNamespace(
                filename="b.pdf",
                summary="z" * 500,
            ),
        ]

        content, links = ds._llm_deliverable(documents, evidence)

        assert captured["max_tokens"] == 500
        prompt = captured["prompt"]
        # Only the first 3 evidence items are shown; evidence 4 is omitted.
        assert "[Evidence 1]" in prompt
        assert "[Evidence 4]" not in prompt
        assert "[Evidence 3]" in prompt
        # Generated markers link back to the (sliced) evidence list.
        assert links
