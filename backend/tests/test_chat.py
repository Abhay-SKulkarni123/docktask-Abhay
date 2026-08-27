import uuid

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.document import Document
from backend.app.models.run import Run

client = TestClient(app)


def _create_document_run() -> uuid.UUID:
    with SessionLocal() as db:
        run = Run()
        db.add(run)
        db.flush()

        db.add(
            Document(
                run_id=run.id,
                filename="chat.txt",
                mime_type="text/plain",
                storage_reference="chat.txt",
                checksum=str(uuid.uuid4()),
                extracted_text="SuperDocs contextual chat test document.",
                summary="SuperDocs contextual chat test document",
                word_count=4,
                character_count=32,
                sentence_count=1,
            )
        )

        db.commit()
        return run.id


def test_chat_returns_unavailable_when_no_llm() -> None:
    """
    In the hermetic test environment the LLM backend is disabled, so the chat
    endpoint must report `ai_available=False` with an empty answer rather than
    fabricating a response (behavior: honest AI-unavailable state).
    """
    run_id = _create_document_run()

    response = client.post(
        f"/runs/{run_id}/chat",
        json={"message": "Summarize the analysis.", "context": "review"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["ai_available"] is False
    assert data["answer"] == ""
    assert data["sources"] == []


def test_chat_missing_run_returns_404() -> None:
    run_id = uuid.uuid4()

    response = client.post(
        f"/runs/{run_id}/chat",
        json={"message": "Hello"},
    )

    assert response.status_code == 404


def test_chat_empty_message_returns_400() -> None:
    run_id = _create_document_run()

    response = client.post(
        f"/runs/{run_id}/chat",
        json={"message": "   "},
    )

    assert response.status_code == 400
