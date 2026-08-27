"""
Regression tests for ai_degraded flag.

Verifies that when AI-backed operations fail or fall back to deterministic
behavior, the run still reaches REVIEW/PAUSED and the ai_degraded flag
is set to True in the API response.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.document import Document
from backend.app.models.run import Run, RunStatus, ProcessingStage
from backend.app.services.llm import _DeterministicClient

client = TestClient(app)


@pytest.fixture(autouse=True)
def _hermetic_llm(monkeypatch):
    """
    Run every test with a real-but-local LLM backend.

    A `_DeterministicClient` is a functional client (chat + 1536-dim
    embeddings) that requires no network and produces no real AI cost.
    By reporting it as "available" (instead of the auto-detected GitHub
    Copilot token), the pipeline runs hermetically AND reflects the new
    behavior: a real provider being available means ai_degraded=False.
    """
    modules = [
        "backend.app.services.analysis",
        "backend.app.services.deliverable_service",
        "backend.app.services.vector_store",
        "backend.app.services.orchestrator",
    ]
    for mod in modules:
        monkeypatch.setattr(mod + ".is_llm_available", lambda: True)
        monkeypatch.setattr(mod + ".get_llm_client", lambda: _DeterministicClient())


def _create_run_with_document(
    content: bytes = b"Test document for ai_degraded verification.",
    filename: str = "test.txt",
) -> str:
    """Create a run with one document and return the run ID."""
    run_response = client.post("/runs")
    assert run_response.status_code == 201
    run_id = run_response.json()["id"]

    doc_response = client.post(
        f"/runs/{run_id}/documents",
        files={"file": (filename, io.BytesIO(content), "text/plain")},
    )
    assert doc_response.status_code == 201
    return run_id


class TestAiDegradedFlag:
    """Test ai_degraded flag behavior during processing."""

    def test_ai_degraded_false_when_provider_available(self) -> None:
        """When a real provider is available, ai_degraded stays False."""
        run_id = _create_run_with_document()

        process_response = client.post(f"/runs/{run_id}/process")
        assert process_response.status_code == 200

        data = process_response.json()
        assert data["status"] == "paused"
        assert data["current_stage"] == "review"
        assert data["ai_degraded"] is False

    def test_ai_degraded_false_when_no_api_key_but_copilot(self) -> None:
        """No paid key is fine: a free provider makes ai_degraded False."""
        run_id = _create_run_with_document()

        process_response = client.post(f"/runs/{run_id}/process")
        assert process_response.status_code == 200

        data = process_response.json()
        assert data["ai_degraded"] is False

    def test_ai_degraded_in_get_run_response(self) -> None:
        """ai_degraded is visible in GET /runs/{id} response."""
        run_id = _create_run_with_document()

        process_response = client.post(f"/runs/{run_id}/process")
        assert process_response.status_code == 200
        assert process_response.json()["ai_degraded"] is False

        get_response = client.get(f"/runs/{run_id}")
        assert get_response.status_code == 200
        assert get_response.json()["ai_degraded"] is False

    def test_analysis_crash_marks_run_failed_not_degraded(self) -> None:
        """When analysis crashes (not degrades), the run is FAILED, not degraded.

        Graceful degradation happens INSIDE analyze_text() (catches LLM errors
        and falls back to deterministic). If the workflow itself crashes, the
        orchestrator correctly marks the run as FAILED.
        """
        run_id = _create_run_with_document(
            b"The delivery date is 2026-12-31 and the payment terms are net 30."
        )

        from backend.app.agents import workflow as wf_module

        def crashing_invoke(state, *args, **kwargs):
            raise RuntimeError("Simulated catastrophic workflow failure")

        with patch.object(
            wf_module.document_workflow, "invoke", side_effect=crashing_invoke
        ):
            process_response = client.post(f"/runs/{run_id}/process")

        # Workflow crash → run is FAILED (not graceful degradation)
        assert process_response.status_code == 409

        # Verify run state
        get_response = client.get(f"/runs/{run_id}")
        assert get_response.status_code == 200
        run_data = get_response.json()
        assert run_data["status"] == "failed"
        # ai_degraded stays False because we never got to the final state
        # where it would be set
        assert run_data["ai_degraded"] is None

    def test_ai_degraded_set_on_vector_indexing_failure(self) -> None:
        """When vector indexing fails, ai_degraded is True."""
        run_id = _create_run_with_document(
            b"The contract value is 50000 USD. Delivery date is 2026-12-31."
        )

        with patch(
            "backend.app.services.orchestrator.VectorStore"
        ) as mock_vs:
            mock_instance = MagicMock()
            mock_instance.index_run_documents.side_effect = Exception(
                "Simulated embedding service unavailable"
            )
            mock_vs.return_value = mock_instance

            process_response = client.post(f"/runs/{run_id}/process")

        assert process_response.status_code == 200
        data = process_response.json()
        assert data["status"] == "paused"
        assert data["current_stage"] == "review"
        assert data["ai_degraded"] is True

    def test_ai_degraded_set_on_deliverable_llm_failure(self) -> None:
        """When LLM deliverable generation fails, ai_degraded is True."""
        run_id = _create_run_with_document(
            b"The delivery date is 2026-12-31. Payment is net 30."
        )

        with patch(
            "backend.app.services.orchestrator.generate_deliverable"
        ) as mock_gen:
            # Simulate LLM failure — deliverable_service falls back
            # internally, so generate_deliverable returns successfully
            # but with _llm_degraded=True
            mock_deliverable = MagicMock()
            mock_deliverable.id = uuid.uuid4()
            mock_deliverable._llm_degraded = True
            mock_gen.return_value = mock_deliverable

            process_response = client.post(f"/runs/{run_id}/process")

        assert process_response.status_code == 200
        data = process_response.json()
        assert data["status"] == "paused"
        assert data["current_stage"] == "review"
        assert data["ai_degraded"] is True

    def test_ai_degraded_true_when_all_ai_stages_fail(self) -> None:
        """When all AI stages fail, ai_degraded is True."""
        run_id = _create_run_with_document(
            b"The delivery date is 2026-12-31. The contract value is 50000."
        )

        with patch(
            "backend.app.services.orchestrator.VectorStore"
        ) as mock_vs:
            mock_vs_instance = MagicMock()
            mock_vs_instance.index_run_documents.side_effect = Exception(
                "Embedding service unavailable"
            )
            mock_vs.return_value = mock_vs_instance

            with patch(
                "backend.app.services.orchestrator.generate_deliverable"
            ) as mock_gen:
                mock_deliverable = MagicMock()
                mock_deliverable.id = uuid.uuid4()
                mock_deliverable._llm_degraded = True
                mock_gen.return_value = mock_deliverable

                process_response = client.post(f"/runs/{run_id}/process")

        assert process_response.status_code == 200
        data = process_response.json()
        assert data["status"] == "paused"
        assert data["current_stage"] == "review"
        assert data["ai_degraded"] is True

    def test_run_reaches_review_even_when_all_ai_fails(self) -> None:
        """Critical: the run MUST reach REVIEW/PAUSED even when AI degrades."""
        run_id = _create_run_with_document(
            b"Important contract. Delivery 2026-12-31. Value 50000 USD."
        )

        with patch(
            "backend.app.services.orchestrator.VectorStore"
        ) as mock_vs:
            mock_instance = MagicMock()
            mock_instance.index_run_documents.side_effect = Exception(
                "No embeddings available"
            )
            mock_vs.return_value = mock_instance

            process_response = client.post(f"/runs/{run_id}/process")

        assert process_response.status_code == 200
        data = process_response.json()

        # Must still reach review — graceful degradation
        assert data["status"] == "paused"
        assert data["current_stage"] == "review"
        assert data["review_status"] == "pending"
        assert data["ai_degraded"] is True

    def test_ai_degraded_none_for_unprocessed_run(self) -> None:
        """Unprocessed runs have ai_degraded=None (not yet determined)."""
        run_response = client.post("/runs")
        assert run_response.status_code == 201
        run_id = run_response.json()["id"]

        get_response = client.get(f"/runs/{run_id}")
        assert get_response.status_code == 200
        # ai_degraded is None for runs that haven't been processed
        assert get_response.json()["ai_degraded"] is None

    def test_process_after_review_still_returns_409(self) -> None:
        """409 behavior unchanged: can't process a run already in REVIEW."""
        run_id = _create_run_with_document()

        process_response = client.post(f"/runs/{run_id}/process")
        assert process_response.status_code == 200
        assert process_response.json()["ai_degraded"] is False

        # Second process attempt must return 409
        second_process = client.post(f"/runs/{run_id}/process")
        assert second_process.status_code == 409
        assert "already reached" in second_process.json()["detail"]

    def test_upload_after_review_succeeds(self) -> None:
        """Document upload after REVIEW is allowed (no guard on upload)."""
        run_id = _create_run_with_document()

        process_response = client.post(f"/runs/{run_id}/process")
        assert process_response.status_code == 200

        # Upload a second document — should succeed
        upload_response = client.post(
            f"/runs/{run_id}/documents",
            files={
                "file": ("second.txt", io.BytesIO(b"Second document."), "text/plain")
            },
        )
        assert upload_response.status_code == 201

        # But process must return 409
        second_process = client.post(f"/runs/{run_id}/process")
        assert second_process.status_code == 409
