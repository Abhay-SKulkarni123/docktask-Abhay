"""
Contextual "Ask SuperDocs" chat service.

Answers a reviewer's question about a single analysis run using only that
run's own context: its documents, extracted evidence, findings, conflicts,
rules-derived results, and deliverable. Queries are scoped strictly to the
provided run id so the assistant can never surface content from other runs,
unrelated documents, or internal platform state.

Evidence-aware responses:
  - The LLM is asked to cite the concrete evidence it relies on using
    [EVIDENCE:N] markers.
  - Only markers that resolve to a real evidence item in *this* run become
    `sources`. Anything unresolved is dropped, so citations are never
    fabricated.

Honesty about AI availability:
  - A real answer is produced only when an LLM backend is available.
  - When no LLM is available (or the call fails) the endpoint returns
    `ai_available=False` with an empty answer, so the UI can show a calm
    "AI assistance is currently unavailable" state rather than pretending a
    result was generated.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.conflict import Conflict
from backend.app.models.deliverable import Deliverable
from backend.app.models.document import Document
from backend.app.models.evidence import Evidence
from backend.app.models.finding import Finding
from backend.app.models.run import Run
from backend.app.services.llm import get_llm_client, is_llm_available

logger = logging.getLogger(__name__)

_MAX_EVIDENCE = 60          # cap how many evidence items are fed to the model
_MAX_EXCERPT = 600          # live excerpt length used in the chat prompt
_MAX_DELIVERABLE = 4000     # preview portion of the deliverable content


def _evidence_for_run(db: Session, run_id) -> list[Evidence]:
    statement = (
        select(Evidence)
        .join(Document, Evidence.document_id == Document.id)
        .where(Document.run_id == run_id)
        .order_by(Document.created_at.asc(), Evidence.created_at.asc())
    )
    return list(db.scalars(statement).all())


def _documents_for_run(db: Session, run_id) -> list[Document]:
    statement = (
        select(Document)
        .where(Document.run_id == run_id)
        .order_by(Document.created_at.asc())
    )
    return list(db.scalars(statement).all())


def _findings_for_run(db: Session, run_id) -> list[Finding]:
    statement = select(Finding).where(Finding.run_id == run_id)
    return list(db.scalars(statement).all())


def _conflicts_for_run(db: Session, run_id) -> list[Conflict]:
    statement = select(Conflict).where(Conflict.run_id == run_id)
    return list(db.scalars(statement).all())


def _deliverable_for_run(db: Session, run_id) -> Deliverable | None:
    return db.scalar(select(Deliverable).where(Deliverable.run_id == run_id))


def _build_context(
    db: Session,
    run_id,
    run: Run,
    view_hint: str | None,
) -> dict[str, Any]:
    """Build a bounded, run-scoped textual context plus an evidence index."""
    documents = _documents_for_run(db, run_id)
    evidence = _evidence_for_run(db, run_id)[:_MAX_EVIDENCE]
    findings = _findings_for_run(db, run_id)
    conflicts = _conflicts_for_run(db, run_id)
    deliverable = _deliverable_for_run(db, run_id)

    evidence_by_id = {str(e.id): e for e in evidence}

    doc_names = {str(d.id): d.filename or "Untitled" for d in documents}

    # evidence index: N (1-based) -> evidence item
    parts: list[str] = ["You are answering a reviewer about a specific analysis."]
    parts.append(f"Analysis status: {run.status} (stage: {run.current_stage}).")
    parts.append("Answer ONLY from the material below. Do not invent facts, sources, or requirements not present here. Never mention files, data, or system details outside what is shown.")

    if documents:
        parts.append("\n## Source documents")
        for d in documents[:12]:
            summary = d.summary or ""
            parts.append(f"- {d.filename}: {summary}")

    if evidence:
        parts.append("\n## Evidence items")
        for i, item in enumerate(evidence, start=1):
            excerpt = (item.excerpt or "")[:_MAX_EXCERPT]
            parts.append(
                f"[EVIDENCE:{i}] Claim: {item.claim}\n"
                f"Excerpt: {excerpt}\n"
                f"Document: {doc_names.get(str(item.document_id), 'Unknown')}"
            )

    if findings:
        parts.append("\n## Findings")
        for f in findings:
            refs = "; ".join(
                str(ref.get("claim") or ref.get("excerpt") or "")[:120]
                for ref in (f.evidence_json or [])[:3]
            )
            parts.append(
                f"- [{f.severity}] {f.title} ({f.status}): {f.description} "
                f"| evidence: {refs or 'none'}"
            )

    if conflicts:
        parts.append("\n## Conflicts")
        for c in conflicts:
            parts.append(
                f"- [{c.severity}] {c.title}: {c.description}"
            )

    if deliverable and deliverable.content:
        preview = deliverable.content[:_MAX_DELIVERABLE]
        parts.append("\n## Deliverable / report (excerpt)")
        parts.append(preview)

    if view_hint:
        parts.append(
            f"\nThe reviewer is currently looking at the '{view_hint}' section "
            "of the app. Keep that in mind when answering."
        )

    parts.append(
        "\nWhen a statement relies on specific evidence, cite it immediately "
        "after with the marker [EVIDENCE:N] (using the evidence numbers above). "
        "Only cite evidence that actually appears above."
    )

    return {
        "prompt": "\n".join(parts),
        "evidence_by_id": evidence_by_id,
        "evidence_ordered": evidence,
        "doc_names": doc_names,
    }


def _parse_sources(
    answer: str,
    evidence_by_id: dict[str, Any],
    evidence_ordered: list[Evidence],
    doc_names: dict[str, str],
) -> list[dict[str, Any]]:
    """Extract a deduped, real-evidence-only source list from [EVIDENCE:N] markers."""
    import re

    sources: list[dict[str, Any]] = []
    seen: set[str] = set()

    for match in re.finditer(r"\[EVIDENCE:(\d+)\]", answer):
        idx = int(match.group(1)) - 1
        if not (0 <= idx < len(evidence_ordered)):
            continue
        item = evidence_ordered[idx]
        key = str(item.id)
        if key in seen:
            continue
        seen.add(key)
        sources.append({
            "evidence_id": key,
            "document_id": str(item.document_id),
            "document_name": doc_names.get(str(item.document_id)),
            "claim": item.claim,
            "excerpt": (item.excerpt or "")[:800],
        })

    return sources


_SYSTEM_PROMPT = (
    "You are SuperDocs's analysis assistant for a document-intelligence review "
    "product. You help a reviewer understand a specific analysis: its documents, "
    "evidence, findings, conflicts, rules results, and deliverable. "
    "Answer clearly and concisely using ONLY the provided run context. Reference "
    "the concrete evidence you rely on using [EVIDENCE:N] markers. Never invent "
    "quotes, sources, numbers, or requirements not present in the context. If the "
    "context does not support answering, say so plainly. Use Markdown for structure."
)


def answer_question(
    db: Session,
    run_id,
    message: str,
    view_hint: str | None = None,
) -> dict[str, Any]:
    """Produce a run-scoped answer to a reviewer question."""
    run = db.get(Run, run_id)
    if run is None:
        raise ValueError(f"Run {run_id} not found")

    if not message or not message.strip():
        raise ValueError("message is required")

    if not is_llm_available():
        logger.info("Chat requested but no LLM backend available (run %s)", run_id)
        return {"answer": "", "sources": [], "ai_available": False}

    ctx = _build_context(db, run_id, run, view_hint)
    client = get_llm_client()

    try:
        result = client.chat(
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": f"{ctx['prompt']}\n\n## Question\n{message}"},
            ],
            temperature=0.2,
            max_tokens=1200,
        )
    except Exception as exc:
        logger.warning("Chat LLM call failed (run %s): %s", run_id, exc)
        return {"answer": "", "sources": [], "ai_available": False}

    answer = (result.text or "").strip()
    if not answer:
        return {"answer": "", "sources": [], "ai_available": False}

    sources = _parse_sources(
        answer,
        ctx["evidence_by_id"],
        ctx["evidence_ordered"],
        ctx["doc_names"],
    )

    # Ensure ALL of the run's evidence is surfaced as clickable sources — the
    # LLM only cites the subset it directly referenced, but reviewers expect to
    # see every piece of evidence underpinning this run (mirroring the
    # deliverable's traceability list). Cited items stay first; the rest follow.
    cited = {s["evidence_id"] for s in sources}
    for item in ctx["evidence_ordered"]:
        key = str(item.id)
        if key in cited:
            continue
        sources.append({
            "evidence_id": key,
            "document_id": str(item.document_id),
            "document_name": ctx["doc_names"].get(str(item.document_id)),
            "claim": item.claim,
            "excerpt": (item.excerpt or "")[:800],
        })

    return {"answer": answer, "sources": sources, "ai_available": True}
