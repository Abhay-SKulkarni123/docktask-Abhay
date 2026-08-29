"""
Deliverable generation service.

Produces a grounded deliverable (register, brief, or report) from a run's
documents and evidence. Every claim in the deliverable traces to the exact
evidence items that support it.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.deliverable import Deliverable
from backend.app.models.document import Document
from backend.app.models.evidence import Evidence
from backend.app.models.run import Run
from backend.app.core.config import settings
from backend.app.services.llm import (
    get_llm_client,
    is_llm_available,
    sanitize_llm_report,
)

logger = logging.getLogger(__name__)


def _gather_evidence(db: Session, run_id: UUID) -> list[Evidence]:
    """Collect all evidence items for a run, ordered by document."""
    statement = (
        select(Evidence)
        .join(Document, Evidence.document_id == Document.id)
        .where(Document.run_id == run_id)
        .order_by(Document.created_at.asc(), Evidence.created_at.asc())
    )
    return list(db.scalars(statement).all())


def _gather_documents(db: Session, run_id: UUID) -> list[Document]:
    """Collect all documents for a run."""
    statement = (
        select(Document)
        .where(Document.run_id == run_id)
        .order_by(Document.created_at.asc())
    )
    return list(db.scalars(statement).all())


def _deterministic_deliverable(
    documents: list[Document],
    evidence: list[Evidence],
) -> tuple[str, list[dict[str, Any]]]:
    """
    Generate a deterministic deliverable without an LLM.

    Returns (content, evidence_links) where evidence_links maps each
    claim in the content to the evidence IDs that support it.
    """
    lines: list[str] = []
    evidence_links: list[dict[str, Any]] = []

    lines.append("# Document Analysis Report")
    lines.append("")
    lines.append("## Source Documents")
    lines.append("")

    for doc in documents:
        lines.append(f"### {doc.filename}")
        lines.append("")
        if doc.summary:
            lines.append(f"**Summary:** {doc.summary}")
            lines.append("")
        if doc.key_entities:
            lines.append("**Key Entities:**")
            for entity in doc.key_entities:
                lines.append(f"- {entity}")
            lines.append("")
        if doc.extracted_text:
            preview = doc.extracted_text[:500]
            lines.append(f"**Content preview:** {preview}")
            lines.append("")

    lines.append("## Evidence Register")
    lines.append("")

    for item in evidence:
        lines.append(f"### Evidence: {item.claim}")
        lines.append("")
        lines.append(f"**Excerpt:** {item.excerpt}")
        if item.start_offset is not None:
            lines.append(f"**Location:** offset {item.start_offset}-{item.end_offset}")
        lines.append("")

        evidence_links.append({
            "claim": item.claim,
            "evidence_id": str(item.id),
            "document_id": str(item.document_id),
        })

    lines.append("## Key Findings")
    lines.append("")

    # Summarize claims from evidence
    seen_subjects: set[str] = set()
    for item in evidence:
        subject = item.claim.split(" is ")[0] if " is " in item.claim else "document"
        if subject not in seen_subjects:
            seen_subjects.add(subject)
            lines.append(f"- **{subject}:** {item.claim}")
            evidence_links.append({
                "claim": f"{subject} finding",
                "evidence_id": str(item.id),
                "document_id": str(item.document_id),
            })

    content = "\n".join(lines)
    return content, evidence_links


def _evidence_source(item: Evidence) -> str:
    """Best-effort source label for an evidence item (usually its filename)."""
    doc = getattr(item, "document", None)
    if doc is not None:
        filename = (doc.filename or "").strip()
        if filename:
            return filename
    return str(item.document_id)


def _build_evidence_register(evidence: list[Evidence]) -> str:
    """Build a complete ``## Evidence Register`` Markdown table from the run's
    real evidence items, one row per item across all source documents.

    The register is rebuilt deterministically from the database so the
    deliverable ALWAYS lists every piece of supporting evidence — never a
    truncated "only the first row" table the LLM may have emitted.
    """
    lines = [
        "## Evidence Register",
        "",
        "| # | Evidence ID | Source Document | Claim | Excerpt |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, item in enumerate(evidence, start=1):
        def _cell(value: str) -> str:
            value = (value or "").replace("|", "\\|").replace("\n", " ").strip()
            if len(value) > 200:
                value = value[:200].rstrip() + "…"
            return value
        lines.append(
            f"| {i} | [EVIDENCE:{i}] | {_cell(_evidence_source(item))} | "
            f"{_cell(item.claim)} | {_cell(item.excerpt)} |"
        )
    return "\n".join(lines)


def _rebuild_evidence_register(content: str, evidence: list[Evidence]) -> str:
    """Replace (or append) the report's Evidence Register with the complete,
    DB-backed register so every evidence item across all files is listed."""
    if not evidence:
        return content
    register = _build_evidence_register(evidence)
    heading = re.search(r"(?m)^##\s*Evidence\s+Register\s*$", content or "")
    if not heading:
        return (content.rstrip() + "\n\n" + register).strip("\n")
    # Keep the prefix (everything before the register heading) and any content
    # that comes AFTER a following heading; drop the LLM's (possibly partial)
    # register table between the heading and that next heading / end of text.
    start = heading.start()
    rest = content[heading.end():]
    next_head = re.search(r"(?m)^(?:#|##)\s+", rest)
    prefix = content[:start].rstrip()
    suffix = rest[next_head.start():].strip("\n") if next_head else ""
    body = prefix + "\n\n" + register
    if suffix:
        body += "\n\n" + suffix
    return body.strip("\n")


def _llm_deliverable(
    documents: list[Document],
    evidence: list[Evidence],
) -> tuple[str, list[dict[str, Any]]]:
    """
    Generate a grounded deliverable using the LLM.

    The LLM is given all evidence items and asked to produce a structured
    report. Each claim in the report is then traced back to the evidence
    that supports it.
    """
    client = get_llm_client()

    # Bound context size so the prompt stays within provider token-rate limits
    # (e.g. Groq free tier 8000 TPM). Cap the number of evidence items and
    # truncate excerpts/summaries rather than sending everything verbatim.
    max_evidence = max(1, settings.deliverable_max_evidence)
    max_excerpt = max(1, settings.deliverable_max_excerpt_chars)
    max_summary = max(1, settings.deliverable_max_summary_chars)
    max_tokens = max(256, settings.deliverable_max_tokens)

    evidence_slice = evidence[:max_evidence]

    # Build the evidence context
    def _truncate(value: str, limit: int) -> str:
        value = (value or "").strip()
        if len(value) <= limit:
            return value
        return value[:limit].rstrip() + "…"

    evidence_context = "\n\n".join(
        f"[Evidence {i+1}] Claim: {_truncate(item.claim, max_excerpt)}\n"
        f"Excerpt: {_truncate(item.excerpt, max_excerpt)}\n"
        f"Document ID: {item.document_id}"
        for i, item in enumerate(evidence_slice)
    )

    document_summaries = "\n\n".join(
        f"Document: {doc.filename}\nSummary: {_truncate(doc.summary or 'N/A', max_summary)}"
        for doc in documents
    )

    prompt = f"""
You are a document analysis assistant. Based on the evidence items below
extracted from a set of related documents, produce a structured report.

The report should include:
1. A title
2. An executive summary
3. A findings section with each finding clearly stated
4. An evidence register showing where each finding comes from

Every finding MUST be traceable to specific evidence items. Do not invent
facts that are not supported by the evidence. If evidence is insufficient
for a claim, say so explicitly.

CRITICAL OUTPUT RULES:
- Return ONLY the final report. The report IS the deliverable.
- Do NOT include any reasoning, thinking steps, planning, drafting notes,
  self-correction, verification commentary, or meta-commentary about how you
  produced the report.
- Do NOT restate the instructions, the input prompts, or list your process.
- Do NOT add internal section headings such as "Analyze User Input",
  "Draft - Section by Section", "Self-Correction/Verification", "Output
  Generation", "Final check", or "Ready". Those are forbidden in the output.
- Do NOT append any post-report drafting or validation sections after the
  report body — e.g. "Review against Constraints", "Constraint Check",
  "Final Polish", "Final Review", "Self-Assessment", or "Resulting Output".
  The report must END at its final section (the evidence register for this
  task); nothing (no checks, no "the draft looks solid", no duplicated
  report) may follow it.
- Begin directly with the report title.

Document summaries:
---
{document_summaries}
---

Evidence items:
---
{evidence_context}
---

Return your report as Markdown. Use [EVIDENCE:N] markers to indicate which
evidence item supports each finding, where N is the evidence number.
"""

    result = client.chat(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise document analysis assistant that "
                    "produces a final, user-facing report. Output ONLY the "
                    "finished report as Markdown. Never include your "
                    "reasoning, planning, drafting notes, self-correction, "
                    "verification commentary, or any meta-commentary about "
                    "how the report was produced. Trace every claim to "
                    "supporting evidence with [EVIDENCE:N] markers. Never "
                    "invent facts."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=max_tokens,
    )

    content = sanitize_llm_report(result.text)

    # Guarantee the Evidence Register lists EVERY evidence item across all
    # source documents — never a truncated "only the first row" table the model
    # may have emitted. The register is rebuilt from the database.
    content = _rebuild_evidence_register(content, evidence)

    # Parse [EVIDENCE:N] markers to build evidence links
    import re

    evidence_links: list[dict[str, Any]] = []
    for match in re.finditer(r"\[EVIDENCE:(\d+)\]", content):
        evidence_index = int(match.group(1)) - 1
        if 0 <= evidence_index < len(evidence):
            item = evidence[evidence_index]
            evidence_links.append({
                "claim": f"Evidence {evidence_index + 1}",
                "evidence_id": str(item.id),
                "document_id": str(item.document_id),
            })

    # If no markers found, link all evidence to the report
    if not evidence_links and evidence:
        for i, item in enumerate(evidence):
            evidence_links.append({
                "claim": f"Evidence {i + 1}",
                "evidence_id": str(item.id),
                "document_id": str(item.document_id),
            })

    return content, evidence_links


def generate_deliverable(
    db: Session,
    run_id: UUID,
    title: str | None = None,
) -> Deliverable:
    """
    Generate a grounded deliverable for a run.

    The deliverable is a structured report where every claim traces to
    the exact evidence items that support it.
    """
    run = db.get(Run, run_id)
    if run is None:
        raise ValueError(f"Run {run_id} not found")

    documents = _gather_documents(db, run_id)
    evidence = _gather_evidence(db, run_id)

    if not documents:
        raise ValueError(f"No documents found for run {run_id}")

    if title is None:
        title = f"Analysis Report — Run {run_id}"

    llm_degraded = False

    if is_llm_available() and evidence:
        try:
            content, evidence_links = _llm_deliverable(documents, evidence)
        except Exception as exc:
            logger.warning(
                "LLM deliverable generation failed, falling back to deterministic: %s",
                exc,
            )
            content, evidence_links = _deterministic_deliverable(documents, evidence)
            llm_degraded = True
    else:
        content, evidence_links = _deterministic_deliverable(documents, evidence)
        if is_llm_available():
            llm_degraded = True

    # Check for existing deliverable (idempotent)
    existing = db.scalar(
        select(Deliverable).where(Deliverable.run_id == run_id)
    )

    if existing:
        existing.title = title
        existing.content = content
        existing.evidence_links = evidence_links
        existing.status = "draft"
        existing.updated_at = run.updated_at
        db.commit()
        db.refresh(existing)
        existing._llm_degraded = llm_degraded
        return existing

    deliverable = Deliverable(
        run_id=run_id,
        title=title,
        content=content,
        evidence_links=evidence_links,
        conflicts=None,
        status="draft",
    )

    db.add(deliverable)
    db.commit()
    db.refresh(deliverable)

    deliverable._llm_degraded = llm_degraded
    logger.info("Generated deliverable %s for run %s", deliverable.id, run_id)

    return deliverable


def get_deliverable(db: Session, run_id: UUID) -> Deliverable | None:
    """Get the deliverable for a run, if one exists."""
    return db.scalar(
        select(Deliverable).where(Deliverable.run_id == run_id)
    )


def list_deliverables(db: Session, run_id: UUID) -> list[Deliverable]:
    """List all deliverables for a run."""
    statement = (
        select(Deliverable)
        .where(Deliverable.run_id == run_id)
        .order_by(Deliverable.created_at.asc())
    )
    return list(db.scalars(statement).all())
