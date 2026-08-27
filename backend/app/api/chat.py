from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.services.chat_service import answer_question


class ChatRequest(BaseModel):
    message: str
    context: str | None = None


class ChatSource(BaseModel):
    evidence_id: str
    document_id: str
    document_name: str | None = None
    claim: str
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource] = []
    ai_available: bool


router = APIRouter(
    prefix="/runs/{run_id}/chat",
    tags=["chat"],
)


@router.post(
    "",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
)
def ask_chat(
    run_id,
    payload: ChatRequest,
    db: Session = Depends(get_db),
) -> ChatResponse:
    """
    Ask a contextual question about a single analysis/run.

    The answer is grounded in the run's own documents, evidence, findings,
    conflicts, and deliverable. When no LLM backend is available the response
    reports `ai_available=False` rather than fabricating an answer.
    """
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="message is required",
        )

    try:
        result: dict[str, Any] = answer_question(
            db,
            run_id,
            message,
            view_hint=payload.context,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return ChatResponse(
        answer=result["answer"],
        sources=result["sources"],
        ai_available=result["ai_available"],
    )
