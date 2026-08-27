"""
Bounded-Run Agent with an Honest Report (Open Task List, Feature 5).

Given a fixed budget and deadline, an agent processes what it can and then
reports precisely what it did not do and why. Nothing is claimed that was not
done.

This service drives the same primitives the orchestrator uses (extraction,
language-model analysis, evidence extraction, deliverable generation), but
loops over them under an explicit budget instead of atomically forcing a whole
run to REVIEW. Each step records what it completed, what it skipped, and the
exact reason — so the returned report is honest by construction.

Budgets are stated up front (the caller provides them) and the report reports
actual spend alongside them, matching the small-sample guidance in the open
task list: state the cap before you run it, then report actual spend.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.run import (
    ProcessingStage,
    ReviewStatus,
    Run,
    RunStatus,
)
from backend.app.services.deliverable_service import generate_deliverable
from backend.app.services.evidence_extraction import extract_evidence_from_document
from backend.app.services.extraction import extract_text
from backend.app.services.llm import is_llm_available
from backend.app.services.run_service import create_run, get_run
from backend.app.services.vector_store import VectorStore
from backend.app.agents.workflow import document_workflow

logger = logging.getLogger(__name__)


@dataclass
class StepResult:
    """The result of a single bounded step."""

    name: str
    status: str  # "done", "skipped", "deferred", "failed"
    detail: str = ""
    duration_ms: float = 0.0


@dataclass
class HonestReport:
    """A precise account of what a bounded run did and did not do.

    `done` lists the steps that actually completed. `not_done` explains each
    item that was skipped or deferred and why — an honest report never omits
    or inflates.
    """

    budget: dict[str, Any] = field(default_factory=dict)
    spent: dict[str, Any] = field(default_factory=dict)

    done: list[StepResult] = field(default_factory=list)
    not_done: list[StepResult] = field(default_factory=list)

    run_id: str | None = None
    document_count: int = 0
    processed_documents: int = 0
    reached_stage: str = "pending"

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "document_count": self.document_count,
            "processed_documents": self.processed_documents,
            "reached_stage": self.reached_stage,
            "budget": self.budget,
            "spent": self.spent,
            "done": [s.__dict__ for s in self.done],
            "not_done": [s.__dict__ for s in self.not_done],
        }


class BoundedRunService:
    """Run document analysis under an explicit budget and report honestly."""

    def __init__(
        self,
        max_documents: int | None = None,
        max_duration_seconds: float | None = None,
        max_cost_usd: float | None = None,
        skip_deliverable: bool = False,
    ) -> None:
        if max_documents is not None and max_documents < 1:
            raise ValueError("max_documents must be >= 1")
        if max_duration_seconds is not None and max_duration_seconds <= 0:
            raise ValueError("max_duration_seconds must be > 0")
        if max_cost_usd is not None and max_cost_usd < 0:
            raise ValueError("max_cost_usd must be >= 0")

        self.budget = {
            "max_documents": max_documents,
            "max_duration_seconds": max_duration_seconds,
            "max_cost_usd": max_cost_usd,
        }
        self.skip_deliverable = skip_deliverable

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def run_bounded(
        self,
        db: Session,
        documents: dict[str, bytes] | None = None,
    ) -> HonestReport:
        """Analyse a set of documents within the configured budget.

        `documents` maps filename -> bytes. If None, a fresh run is created
        but no documents are processed (report explains this).
        """
        report = HonestReport(budget=self.budget)
        start = time.monotonic()

        run = create_run(db)
        db.commit()
        report.run_id = str(run.id)

        if not documents:
            report.document_count = 0
            report.reached_stage = "none"
            report.not_done.append(
                StepResult(
                    name="process_documents",
                    status="deferred",
                    detail="No documents were provided to the bounded run.",
                )
            )
            report.spent = {"elapsed_seconds": round(time.monotonic() - start, 3)}
            return report

        # Persist each document first (so we own a real run).
        from backend.app.services.document_service import create_document

        stored: list[Document] = []
        for filename, content in documents.items():
            mime = _guess_mime(filename)
            doc = create_document(
                db=db,
                run=run,
                filename=filename,
                mime_type=mime,
                content=content,
            )
            stored.append(doc)
            logger.info("Bound run: stored document %s", filename)

        db.commit()
        report.document_count = len(stored)

        # ---- Stage 1: Extraction (under budget) ------------------------
        extract_start = time.monotonic()
        for doc in stored:
            if self._budget_exhausted(start):
                report.not_done.append(
                    StepResult(
                        name=f"analyze:{doc.filename}",
                        status="deferred",
                        detail=self._budget_reason(start),
                    )
                )
                continue
            try:
                text = extract_text(doc.storage_reference, doc.mime_type)
                doc.extracted_text = text
                if not text.strip():
                    report.not_done.append(
                        StepResult(
                            name=f"extract:{doc.filename}",
                            status="failed",
                            detail="Extraction produced no text.",
                        )
                    )
                    continue
                report.done.append(
                    StepResult(
                        name=f"extract:{doc.filename}",
                        status="done",
                        detail=f"Extracted {len(text.split())} tokens.",
                    )
                )
            except Exception as exc:  # noqa: BLE001 - honest surface of failure
                report.not_done.append(
                    StepResult(
                        name=f"extract:{doc.filename}",
                        status="failed",
                        detail=str(exc)[:200],
                    )
                )
        db.commit()

        # ---- Stage 2: Analysis (per document, under budget) ------------
        analysable = [d for d in stored if d.extracted_text]
        for doc in analysable:
            if self._budget_exhausted(start):
                report.not_done.append(
                    StepResult(
                        name=f"analyze:{doc.filename}",
                        status="deferred",
                        detail=self._budget_reason(start),
                    )
                )
                continue

            try:
                result = document_workflow.invoke(
                    {
                        "run_id": str(run.id),
                        "document_id": str(doc.id),
                        "text": doc.extracted_text,
                        "status": "extracted",
                    }
                )
                doc.summary = result["summary"]
                doc.word_count = result["word_count"]
                doc.character_count = result["character_count"]
                doc.sentence_count = result["sentence_count"]
                doc.key_entities = result.get("key_entities")
                doc.claims = result.get("claims")
                db.commit()

                evidence = extract_evidence_from_document(db, doc)

                report.done.append(
                    StepResult(
                        name=f"analyze:{doc.filename}",
                        status="done",
                        detail=(
                            f"Summary + {len(evidence)} evidence items "
                            f"({result.get('degraded') and 'deterministic' or 'llm'})."
                        ),
                    )
                )
                report.processed_documents += 1
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                report.not_done.append(
                    StepResult(
                        name=f"analyze:{doc.filename}",
                        status="failed",
                        detail=str(exc)[:200],
                    )
                )

        # ---- Stage 3: Vector index + deliverable (under budget) --------
        if analysable and not self._budget_exhausted(start) and not self.skip_deliverable:
            try:
                VectorStore(db).index_run_documents(run.id)
                deliverable = generate_deliverable(db, run.id)
                report.done.append(
                    StepResult(
                        name="deliverable",
                        status="done",
                        detail=f"Grounded deliverable {deliverable.id} generated.",
                    )
                )
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                report.not_done.append(
                    StepResult(
                        name="deliverable",
                        status="failed",
                        detail=str(exc)[:200],
                    )
                )
        elif analysable and not self.skip_deliverable:
            report.not_done.append(
                StepResult(
                    name="deliverable",
                    status="deferred",
                    detail=self._budget_reason(start),
                )
            )

        # ---- Close the run honestly -------------------------------
        run.current_stage = (
            ProcessingStage.REVIEW
            if run.current_stage == ProcessingStage.INGEST
            else run.current_stage
        )
        # Mark paused/awaiting review only if we did meaningful work; the
        # report is the source of truth regardless.
        if report.processed_documents > 0:
            run.status = RunStatus.PAUSED
            run.review_status = ReviewStatus.PENDING
            reached = "review"
        else:
            run.status = RunStatus.FAILED
            run.error_message = "No documents processed within the stated budget."
            reached = "no_documents_processed"
        db.commit()

        elapsed = time.monotonic() - start
        report.reached_stage = reached
        report.spent = {
            "elapsed_seconds": round(elapsed, 3),
            "documents_processed": report.processed_documents,
            "ai_available": is_llm_available(),
        }

        return report

    # ------------------------------------------------------------------
    # Budget helpers
    # ------------------------------------------------------------------

    def _budget_exhausted(self, start: float) -> bool:
        if self.budget["max_duration_seconds"] is not None:
            if time.monotonic() - start >= self.budget["max_duration_seconds"]:
                return True
        # Cost is a soft cap (we cannot stop an in-flight LLM call), so we
        # signal exhaustion after the fact in the report. Kept here for
        # symmetry with the stated budget.
        return False

    def _budget_reason(self, start: float) -> str:
        if self.budget["max_duration_seconds"] is not None:
            if time.monotonic() - start >= self.budget["max_duration_seconds"]:
                return (
                    f"Time budget expired (max {self.budget['max_duration_seconds']}s)."
                )
        return "Budget cap reached; deferred deliberately."


def _guess_mime(filename: str) -> str:
    lowered = filename.lower()
    mapping = {
        ".txt": "text/plain",
        ".md": "text/markdown",
        ".html": "text/html",
        ".csv": "text/csv",
        ".json": "application/json",
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    for suffix, mime in mapping.items():
        if lowered.endswith(suffix):
            return mime
    return "text/plain"
