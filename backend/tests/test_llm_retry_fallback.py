"""
LLM retry and fallback regression tests.

Covers the retry-predicate fix for HTTP 429 insufficient_quota errors:
  1. Successful LLM call (mocked)
  2. Transient provider failure retries appropriately
  3. Insufficient-quota failure does NOT retry repeatedly
  4. Deterministic fallback executes after provider failure
  5. Embedding failure does not crash processing pipeline
  6. Deliverable generation fallback works
  7. Existing behavior preserved (deterministic client works)
"""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch

import httpx

from backend.app.services.llm import (
    EMBEDDING_MODEL_DIM,
    _OpenAIClient,
    _DeterministicClient,
    _is_retryable_llm_error,
    get_llm_client,
    is_llm_available,
)


def _make_rate_limit_error(
    message: str,
    error_type: str = "rate_limit_exceeded",
    status_code: int = 429,
) -> Exception:
    """Create a mock OpenAI RateLimitError."""
    from openai import RateLimitError

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(
        status_code,
        request=request,
        json={
            "error": {
                "message": message,
                "type": error_type,
                "code": error_type,
            }
        },
    )
    return RateLimitError(
        message=message,
        response=response,
        body={"error": {"type": error_type, "code": error_type}},
    )


def _make_server_error(
    message: str = "Internal server error",
    status_code: int = 500,
) -> Exception:
    """Create a mock OpenAI APIStatusError (5xx)."""
    from openai import APIStatusError

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(
        status_code,
        request=request,
        json={"error": {"message": message, "type": "server_error"}},
    )
    return APIStatusError(
        message=message,
        response=response,
        body={"error": {"message": message}},
    )


def _make_auth_error(
    message: str = "Invalid API key",
) -> Exception:
    """Create a mock OpenAI AuthenticationError."""
    from openai import AuthenticationError

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx.Response(
        401,
        request=request,
        json={"error": {"message": message, "type": "invalid_request_error"}},
    )
    return AuthenticationError(
        message=message,
        response=response,
        body={"error": {"message": message}},
    )


def _make_groq_daily_limit_error(
    message: str = (
        "Rate limit reached for model `qwen/qwen3.6-27b` organization "
        "`org-xxxx` on tokens per day (TPD): Limit 200000, Used 200000, "
        "Requested 42. Please try again in 24h. "
        "code: rate_limit_exceeded"
    ),
    error_type: str = "rate_limit_exceeded",
) -> Exception:
    """Create a mock OpenAI RateLimitError modelling Groq's daily (TPD) budget
    exhaustion — the error that must NOT be retried."""
    from openai import RateLimitError

    request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    response = httpx.Response(
        429,
        request=request,
        json={"error": {"message": message, "type": error_type, "code": error_type}},
    )
    return RateLimitError(
        message=message,
        response=response,
        body={"error": {"message": message, "type": error_type, "code": error_type}},
    )


class TestRetryPredicate(unittest.TestCase):
    """Test the _is_retryable_llm_error predicate."""

    def test_insufficient_quota_is_not_retryable(self) -> None:
        exc = _make_rate_limit_error(
            "You exceeded your current quota",
            error_type="insufficient_quota",
        )
        assert _is_retryable_llm_error(exc) is False

    def test_transient_rate_limit_is_retryable(self) -> None:
        exc = _make_rate_limit_error(
            "Rate limit reached for gpt-4o-mini on tokens per min",
            error_type="rate_limit_exceeded",
        )
        assert _is_retryable_llm_error(exc) is True

    def test_auth_error_is_not_retryable(self) -> None:
        exc = _make_auth_error("Invalid API key")
        assert _is_retryable_llm_error(exc) is False

    def test_server_error_is_retryable(self) -> None:
        exc = _make_server_error("Internal server error", 500)
        assert _is_retryable_llm_error(exc) is True

    def test_4xx_client_error_is_not_retryable(self) -> None:
        from openai import APIStatusError

        request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
        response = httpx.Response(
            400,
            request=request,
            json={"error": {"message": "Bad request", "type": "invalid_request_error"}},
        )
        exc = APIStatusError(
            message="Bad request",
            response=response,
            body={"error": {"message": "Bad request"}},
        )
        assert _is_retryable_llm_error(exc) is False

    def test_network_error_is_retryable(self) -> None:
        exc = ConnectionError("Connection refused")
        assert _is_retryable_llm_error(exc) is True

    def test_timeout_error_is_retryable(self) -> None:
        exc = TimeoutError("Request timed out")
        assert _is_retryable_llm_error(exc) is True

    def test_generic_exception_is_retryable(self) -> None:
        exc = RuntimeError("Something unexpected")
        assert _is_retryable_llm_error(exc) is True

    def test_daily_token_limit_not_retryable(self) -> None:
        """A 429 reporting daily (TPD) token exhaustion must NOT be retried."""
        exc = _make_groq_daily_limit_error()
        assert _is_retryable_llm_error(exc) is False

    def test_daily_usage_limit_not_retryable(self) -> None:
        """'you exceeded your current daily usage limits' is not retryable."""
        exc = _make_rate_limit_error(
            "You exceeded your current daily usage limits.",
            error_type="rate_limit_exceeded",
        )
        assert _is_retryable_llm_error(exc) is False

    def test_per_minute_limit_is_retryable(self) -> None:
        """A per-minute Groq-style rate limit stays retryable (transient)."""
        exc = _make_rate_limit_error(
            "Rate limit reached for model `qwen/qwen3.6-27b` on tokens per "
            "minute (TPM): Limit 8000. code: rate_limit_exceeded",
            error_type="rate_limit_exceeded",
        )
        assert _is_retryable_llm_error(exc) is True


class TestLLMQuotaFailureNoRetry(unittest.TestCase):
    """Test that insufficient_quota fails immediately without retrying."""

    @patch("backend.app.services.llm.settings")
    def test_chat_quota_failure_no_retry(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        quota_error = _make_rate_limit_error(
            "You exceeded your current quota",
            error_type="insufficient_quota",
        )

        with patch.object(
            client._client.chat.completions, "create", side_effect=quota_error
        ) as mock_create:
            with self.assertRaises(Exception) as ctx:
                client.chat([{"role": "user", "content": "test"}])

            # Should have been called exactly once — no retry
            assert mock_create.call_count == 1
            assert "insufficient_quota" in str(ctx.exception).lower() or \
                   "quota" in str(ctx.exception).lower()

    @patch("backend.app.services.llm.settings")
    def test_embed_quota_failure_no_retry(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        quota_error = _make_rate_limit_error(
            "You exceeded your current quota",
            error_type="insufficient_quota",
        )

        with patch.object(
            client._client.embeddings, "create", side_effect=quota_error
        ) as mock_create:
            with self.assertRaises(Exception) as ctx:
                client.embed(["test text"])

            # Should have been called exactly once — no retry
            assert mock_create.call_count == 1

    @patch("backend.app.services.llm.settings")
    def test_auth_failure_no_retry(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        auth_error = _make_auth_error("Invalid API key")

        with patch.object(
            client._client.chat.completions, "create", side_effect=auth_error
        ) as mock_create:
            with self.assertRaises(Exception):
                client.chat([{"role": "user", "content": "test"}])

            assert mock_create.call_count == 1


class TestLLMTransientRetry(unittest.TestCase):
    """Test that transient errors ARE retried."""

    @patch("backend.app.services.llm.settings")
    def test_chat_transient_rate_limit_retries(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        rate_limit_error = _make_rate_limit_error(
            "Rate limit reached",
            error_type="rate_limit_exceeded",
        )

        # First 2 calls fail, third succeeds
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "success"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 10
        mock_response.usage.completion_tokens = 5

        with patch.object(
            client._client.chat.completions,
            "create",
            side_effect=[rate_limit_error, rate_limit_error, mock_response],
        ) as mock_create:
            result = client.chat([{"role": "user", "content": "test"}])

            # Should have been called 3 times (2 failures + 1 success)
            assert mock_create.call_count == 3
            assert result.text == "success"

    @patch("backend.app.services.llm.settings")
    def test_chat_server_error_retries(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        server_error = _make_server_error("Internal server error", 500)

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "ok"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 5
        mock_response.usage.completion_tokens = 3

        with patch.object(
            client._client.chat.completions,
            "create",
            side_effect=[server_error, mock_response],
        ) as mock_create:
            result = client.chat([{"role": "user", "content": "test"}])

            assert mock_create.call_count == 2
            assert result.text == "ok"


class TestDailyTokenExhaustionNoRetry(unittest.TestCase):
    """Test that daily (TPD) token exhaustion fails immediately with no retry,
    then the caller falls back to the deterministic path."""

    @patch("backend.app.services.llm.settings")
    def test_chat_daily_token_limit_no_retry(self, mock_settings: MagicMock) -> None:
        """A Groq daily-limit 429 must call the API exactly once (no retry)."""
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        tpd_error = _make_groq_daily_limit_error()

        with patch.object(
            client._client.chat.completions, "create", side_effect=tpd_error
        ) as mock_create:
            with self.assertRaises(Exception):
                client.chat([{"role": "user", "content": "test"}])

            # No retries — daily exhaustion is permanent.
            assert mock_create.call_count == 1

    @patch("backend.app.services.llm.settings")
    def test_embed_daily_token_limit_no_retry(self, mock_settings: MagicMock) -> None:
        """Same no-retry guarantee for the embeddings path."""
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        tpd_error = _make_groq_daily_limit_error()

        with patch.object(
            client._client.embeddings, "create", side_effect=tpd_error
        ) as mock_create:
            with self.assertRaises(Exception):
                client.embed(["test text"])

            assert mock_create.call_count == 1

    def test_analyze_text_falls_back_on_daily_limit(self) -> None:
        """End-to-end: a daily-limit 429 on the real client (which performs no
        retries) falls back to deterministic analysis."""
        from backend.app.services.analysis import analyze_text

        with patch(
            "backend.app.services.analysis.is_llm_available", return_value=True
        ):
            with patch(
                "backend.app.services.analysis.get_llm_client"
            ) as mock_get_client:
                mock_client = MagicMock()
                mock_client.chat.side_effect = _make_groq_daily_limit_error()
                mock_get_client.return_value = mock_client

                result = analyze_text("The delivery date is 2026-12-31.")

                assert result["summary"] is not None
                assert result["word_count"] > 0
                assert result["degraded"] is True


class TestLLMSuccessPathUnchanged(unittest.TestCase):
    """A healthy LLM request must return normally without extra attempts."""

    @patch("backend.app.services.llm.settings")
    def test_chat_success_single_call(self, mock_settings: MagicMock) -> None:
        mock_settings.openai_api_key = "test-key"

        client = _OpenAIClient()

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "ok"
        mock_response.usage = MagicMock()
        mock_response.usage.prompt_tokens = 5
        mock_response.usage.completion_tokens = 3
        mock_response.model = "test-model"
        mock_response.id = "cmpl-test"

        with patch.object(
            client._client.chat.completions, "create", return_value=mock_response
        ) as mock_create:
            result = client.chat([{"role": "user", "content": "test"}])

            assert mock_create.call_count == 1
            assert result.text == "ok"


class TestDeterministicFallbackAfterProviderFailure(unittest.TestCase):
    """Test that deterministic fallback executes after LLM failure."""

    def test_analyze_text_falls_back_on_llm_failure(self) -> None:
        from backend.app.services.analysis import analyze_text

        # Force is_llm_available to return True, then make LLM fail
        with patch(
            "backend.app.services.analysis.is_llm_available", return_value=True
        ):
            with patch(
                "backend.app.services.analysis.get_llm_client"
            ) as mock_get_client:
                mock_client = MagicMock()
                mock_client.chat.side_effect = Exception("LLM unavailable")
                mock_get_client.return_value = mock_client

                result = analyze_text("The delivery date is 2026-12-31.")

                # Should have fallen back to deterministic
                assert result["summary"] is not None
                assert result["word_count"] > 0

    def test_deterministic_client_works_without_key(self) -> None:
        """Existing behavior: deterministic client produces real output."""
        client = _DeterministicClient()

        result = client.chat([{"role": "user", "content": "Summarize: the contract is valid."}])
        assert result.text is not None
        assert len(result.text) > 0
        assert result.usage.model == "deterministic-fallback"
        assert result.usage.cost == 0.0

    def test_deterministic_client_embeddings_work(self) -> None:
        client = _DeterministicClient()
        embeddings = client.embed(["hello world", "test text"])
        assert len(embeddings) == 2
        assert len(embeddings[0]) == EMBEDDING_MODEL_DIM


class TestEmbeddingFailureGracefulDegradation(unittest.TestCase):
    """Test that embedding failure does not crash processing pipeline."""

    def test_vector_indexing_continues_after_embed_failure(self) -> None:
        """The orchestrator catches vector indexing exceptions and continues."""
        from fastapi.testclient import TestClient

        from backend.app.main import app

        with TestClient(app) as client:
            # Create a run
            run_response = client.post("/runs")
            assert run_response.status_code == 201
            run_id = run_response.json()["id"]

            # Upload a document
            import io

            doc_response = client.post(
                f"/runs/{run_id}/documents",
                files={
                    "file": (
                        "test.txt",
                        io.BytesIO(b"The delivery date is 2026-12-31."),
                        "text/plain",
                    )
                },
            )
            assert doc_response.status_code == 201

            # Process — vector indexing may fail but process should complete
            with patch(
                "backend.app.services.orchestrator.VectorStore"
            ) as mock_vs:
                mock_instance = MagicMock()
                mock_instance.index_run_documents.side_effect = Exception(
                    "Embedding service unavailable"
                )
                mock_vs.return_value = mock_instance

                process_response = client.post(f"/runs/{run_id}/process")
                # Should still return 200 (vector failure is non-fatal)
                assert process_response.status_code == 200


class TestDeliverableFallback(unittest.TestCase):
    """Test that deliverable generation falls back on LLM failure."""

    def test_deliverable_falls_back_to_deterministic_on_llm_failure(self) -> None:
        from backend.app.services.deliverable_service import generate_deliverable
        from backend.app.db.session import SessionLocal
        from backend.app.models.run import Run, RunStatus, ProcessingStage
        from backend.app.models.document import Document
        import uuid

        with SessionLocal() as db:
            # Create a run directly
            run = Run(
                status=RunStatus.PAUSED,
                current_stage=ProcessingStage.REVIEW,
            )
            db.add(run)
            db.commit()
            db.refresh(run)

            # Add a document
            doc = Document(
                run_id=run.id,
                filename="test.txt",
                mime_type="text/plain",
                storage_reference="/tmp/test.txt",
                checksum="abc123",
                extracted_text="The delivery date is 2026-12-31.",
                summary="Test document.",
                word_count=7,
                character_count=38,
                sentence_count=1,
            )
            db.add(doc)
            db.commit()

            # Force LLM path to fail
            with patch(
                "backend.app.services.deliverable_service.is_llm_available",
                return_value=True,
            ):
                with patch(
                    "backend.app.services.deliverable_service.get_llm_client"
                ) as mock_get:
                    mock_client = MagicMock()
                    mock_client.chat.side_effect = Exception("LLM unavailable")
                    mock_get.return_value = mock_client

                    deliverable = generate_deliverable(db, run.id)

                    # Should have fallen back to deterministic
                    assert deliverable is not None
                    assert deliverable.content is not None
                    assert "Document Analysis Report" in deliverable.content


if __name__ == "__main__":
    unittest.main()
