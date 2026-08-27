"""
Evidence extraction service.

Creates Evidence records from LLM-extracted claims, with character offsets
that trace each claim back to its exact location in the source document.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.evidence import Evidence

logger = logging.getLogger(__name__)


def _find_offset(text: str, excerpt: str) -> tuple[int | None, int | None]:
    """
    Find the character offset of an excerpt within the document text.

    Returns (start_offset, end_offset) or (None, None) if not found.
    """
    if not excerpt or not text:
        return None, None

    # Try exact match first
    start = text.find(excerpt)
    if start != -1:
        return start, start + len(excerpt)

    # Try case-insensitive match
    lower_text = text.lower()
    lower_excerpt = excerpt.lower()
    start = lower_text.find(lower_excerpt)
    if start != -1:
        return start, start + len(excerpt)

    # Try matching on the first 100 chars of the excerpt.
    # Only the matched portion is reported — we never fabricate
    # offsets beyond what was actually found (floor behavior B5).
    if len(excerpt) > 100:
        short = excerpt[:100]
        start = text.find(short)
        if start != -1:
            return start, start + len(short)

    return None, None


def extract_evidence_from_claims(
    db: Session,
    document: Document,
    claims: list[dict[str, Any]],
) -> list[Evidence]:
    """
    Create Evidence records from LLM-extracted claims.

    Each claim should have 'subject', 'value', and 'excerpt' fields.
    The excerpt is used to find the character offset in the source text.
    """
    if not document.extracted_text:
        logger.warning(
            "Cannot extract evidence for document %s: no extracted text",
            document.id,
        )
        return []

    text = document.extracted_text
    evidence_items: list[Evidence] = []

    for claim in claims:
        excerpt = claim.get("excerpt", "")
        subject = claim.get("subject", "")
        value = claim.get("value", "")

        # Build a human-readable claim string
        claim_text = f"{subject} is {value}" if subject and value else excerpt

        start_offset, end_offset = _find_offset(text, excerpt)

        evidence = Evidence(
            document_id=document.id,
            claim=claim_text,
            excerpt=excerpt or claim_text,
            start_offset=start_offset,
            end_offset=end_offset,
        )

        db.add(evidence)
        evidence_items.append(evidence)

    if evidence_items:
        db.commit()
        for item in evidence_items:
            db.refresh(item)

    logger.info(
        "Extracted %d evidence items from document %s",
        len(evidence_items),
        document.id,
    )

    return evidence_items


def extract_evidence_from_document(
    db: Session,
    document: Document,
) -> list[Evidence]:
    """
    Extract evidence from a document's claims field (populated by the LLM
    analysis stage).

    If the document has no structured claims, falls back to creating
    evidence from the document's key entities.
    """
    claims = document.claims or []

    if claims:
        return extract_evidence_from_claims(db, document, claims)

    # Fallback: create evidence from key entities
    entities = document.key_entities or []

    if not entities:
        # Last resort: use the summary as a single claim
        if document.summary:
            return extract_evidence_from_claims(
                db,
                document,
                [{"subject": "document", "value": document.summary, "excerpt": document.summary}],
            )
        return []

    fallback_claims = [
        {"subject": "entity", "value": entity, "excerpt": entity}
        for entity in entities
    ]

    return extract_evidence_from_claims(db, document, fallback_claims)
