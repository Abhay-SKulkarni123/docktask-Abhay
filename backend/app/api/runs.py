import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from backend.app.db.session import get_db, SessionLocal
from backend.app.models.document import Document
from backend.app.models.evidence import Evidence, EvidenceResponse
from backend.app.models.finding import Finding
from backend.app.models.conflict import Conflict
from backend.app.schemas.run import RunResponse
from backend.app.services.orchestrator import (
    OrchestrationError,
    approve_run,
    process_run,
    reject_run,
)
from backend.app.services.run_service import create_run, get_run, list_runs
from backend.app.schemas.conflict import ConflictResponse
from backend.app.services.conflict_service import detect_conflicts, list_conflicts
from backend.app.schemas.deliverable import DeliverableResponse
from backend.app.services.deliverable_service import (
    generate_deliverable,
    get_deliverable,
    list_deliverables,
)
from backend.app.services.file_watcher import FileWatcher, start_watcher


# Track active watchers by run_id
_active_watchers: dict[str, FileWatcher] = {}


class WatcherStartRequest(BaseModel):
    watch_dir: str


class WatcherStatusResponse(BaseModel):
    run_id: str
    active: bool
    watch_dir: str | None = None


class DocumentSummary(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: str
    summary: str | None = None
    word_count: int | None = None
    character_count: int | None = None
    sentence_count: int | None = None
    key_entities: list | None = None
    claims: list | None = None
    created_at: Any

    model_config = ConfigDict(from_attributes=True)


class DeliverableSummary(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    content: str
    evidence_links: list | None = None
    conflicts: list | None = None

    model_config = ConfigDict(from_attributes=True)


class RunDetailResponse(BaseModel):
    run: RunResponse
    documents: list[DocumentSummary]
    deliverable: DeliverableSummary | None = None
    findings_count: int
    open_findings_count: int
    conflicts_count: int


router = APIRouter(
    prefix="/runs",
    tags=["runs"],
)


@router.post(
    "",
    response_model=RunResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_new_run(
    db: Session = Depends(get_db),
) -> RunResponse:
    return create_run(db)


@router.get(
    "",
    response_model=list[RunResponse],
)
def list_existing_runs(
    db: Session = Depends(get_db),
) -> list[RunResponse]:
    return list_runs(db)


@router.get(
    "/{run_id}",
    response_model=RunResponse,
)
def get_existing_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunResponse:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    return run


@router.get(
    "/{run_id}/detail",
    response_model=RunDetailResponse,
)
def get_run_detail(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunDetailResponse:
    """
    Composite payload for the review interface: run state, document
    summaries, deliverable, and finding/conflict counts in one call.
    """
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    documents = (
        db.query(Document)
        .filter(Document.run_id == run_id)
        .order_by(Document.created_at.asc())
        .all()
    )

    findings = (
        db.query(Finding)
        .filter(Finding.run_id == run_id)
        .all()
    )

    conflicts_count = (
        db.query(Conflict)
        .filter(Conflict.run_id == run_id)
        .count()
    )

    deliverable = get_deliverable(db, run_id)

    return RunDetailResponse(
        run=RunResponse.model_validate(run),
        documents=[DocumentSummary.model_validate(doc) for doc in documents],
        deliverable=(
            DeliverableSummary.model_validate(deliverable)
            if deliverable
            else None
        ),
        findings_count=len(findings),
        open_findings_count=sum(
            1 for f in findings if f.status.value == "open"
        ),
        conflicts_count=conflicts_count,
    )

@router.post(
    "/{run_id}/process",
    response_model=RunResponse,
)
def process_existing_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunResponse:
    try:
        return process_run(db, run_id)
    except OrchestrationError as exc:
        message = str(exc)

        if "was not found" in message:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from exc

@router.post(
    "/{run_id}/approve",
    response_model=RunResponse,
)
def approve_existing_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunResponse:
    try:
        return approve_run(db, run_id)
    except OrchestrationError as exc:
        message = str(exc)

        if "was not found" in message:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from exc


@router.post(
    "/{run_id}/reject",
    response_model=RunResponse,
)
def reject_existing_run(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> RunResponse:
    try:
        return reject_run(db, run_id)
    except OrchestrationError as exc:
        message = str(exc)

        if "was not found" in message:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=message,
        ) from exc

@router.get(
    "/{run_id}/conflicts",
    response_model=list[ConflictResponse],
)
def get_run_conflicts(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ConflictResponse]:
    return list_conflicts(db, run_id)

@router.post("/{run_id}/conflicts", response_model=list[ConflictResponse])
def detect_run_conflicts(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[ConflictResponse]:
    return detect_conflicts(db, run_id)


@router.get(
    "/{run_id}/evidence",
    response_model=list[EvidenceResponse],
)
def get_run_evidence(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> list[EvidenceResponse]:
    """
    All evidence items for a run, ordered by document then creation time.
    Powers the Evidence tab in the review interface.
    """
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    items = (
        db.query(Evidence)
        .join(Document, Evidence.document_id == Document.id)
        .filter(Document.run_id == run_id)
        .order_by(Document.created_at.asc(), Evidence.created_at.asc())
        .all()
    )

    return items


@router.post(
    "/{run_id}/deliverable",
    response_model=DeliverableResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_run_deliverable(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> DeliverableResponse:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    try:
        return generate_deliverable(db, run_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get(
    "/{run_id}/deliverable",
    response_model=DeliverableResponse | None,
)
def get_run_deliverable(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> DeliverableResponse | None:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    return get_deliverable(db, run_id)


@router.post(
    "/{run_id}/watch",
    response_model=WatcherStatusResponse,
)
def start_run_watcher(
    run_id: uuid.UUID,
    payload: WatcherStartRequest,
    db: Session = Depends(get_db),
) -> WatcherStatusResponse:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    run_key = str(run_id)

    if run_key in _active_watchers:
        return WatcherStatusResponse(
            run_id=run_key,
            active=True,
            watch_dir=_active_watchers[run_key]._watch_dir,
        )

    watcher = start_watcher(
        db_factory=SessionLocal,
        watch_dir=payload.watch_dir,
        run_id=run_id,
    )

    _active_watchers[run_key] = watcher

    return WatcherStatusResponse(
        run_id=run_key,
        active=True,
        watch_dir=payload.watch_dir,
    )


@router.post(
    "/{run_id}/watch/stop",
    response_model=WatcherStatusResponse,
)
def stop_run_watcher(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> WatcherStatusResponse:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    run_key = str(run_id)

    if run_key in _active_watchers:
        watcher = _active_watchers.pop(run_key)
        watcher.stop()
        return WatcherStatusResponse(
            run_id=run_key,
            active=False,
        )

    return WatcherStatusResponse(
        run_id=run_key,
        active=False,
    )


@router.get(
    "/{run_id}/watch",
    response_model=WatcherStatusResponse,
)
def get_run_watcher(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> WatcherStatusResponse:
    run = get_run(db, run_id)

    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Run not found",
        )

    run_key = str(run_id)

    if run_key in _active_watchers:
        watcher = _active_watchers[run_key]
        return WatcherStatusResponse(
            run_id=run_key,
            active=True,
            watch_dir=str(watcher._watch_dir),
        )

    return WatcherStatusResponse(
        run_id=run_key,
        active=False,
    )
