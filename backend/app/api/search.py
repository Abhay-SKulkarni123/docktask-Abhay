from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.services.run_service import get_run
from backend.app.services.vector_store import VectorStore


router = APIRouter(
    prefix="/runs/{run_id}/search",
    tags=["search"],
)


class SearchRequest(BaseModel):
    query: str
    limit: int = 5


class SearchHit(BaseModel):
    document_id: UUID
    filename: str
    similarity: float
    excerpt: str


@router.post(
    "",
    response_model=list[SearchHit],
)
def search_documents(
    run_id: UUID,
    payload: SearchRequest,
    db: Session = Depends(get_db),
) -> list[SearchHit]:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    vector_store = VectorStore(db)

    if not vector_store.is_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector search is not available",
        )

    results = vector_store.similarity_search(
        query=payload.query,
        run_id=run_id,
        limit=payload.limit,
    )

    hits: list[SearchHit] = []
    for document, score in results:
        excerpt = document.extracted_text or document.summary or ""
        if len(excerpt) > 200:
            excerpt = excerpt[:200] + "..."

        hits.append(
            SearchHit(
                document_id=document.id,
                filename=document.filename,
                similarity=round(score, 4),
                excerpt=excerpt,
            )
        )

    return hits
