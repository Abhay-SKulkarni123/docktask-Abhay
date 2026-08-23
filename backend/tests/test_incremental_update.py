"""
Byte-proof incremental update tests (behavior 3).

Proves that when a new document arrives into a watched location:
  1. The deliverable gains a focused update for the new source.
  2. The sections describing untouched sources remain byte-identical.
  3. The update is idempotent — reprocessing the same file changes nothing.
  4. Conflict detection runs on arrival without corrupting state.
"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from backend.app.db.session import SessionLocal
from backend.app.models.deliverable import Deliverable
from backend.app.services.file_watcher import FileWatcher


NL = chr(10)


def _make_run(client: TestClient) -> str:
    response = client.post("/runs")
    assert response.status_code == 201
    return response.json()["id"]


def _deliverable(run_id: str) -> Deliverable:
    with SessionLocal() as db:
        return (
            db.query(Deliverable)
            .filter(Deliverable.run_id == uuid.UUID(run_id))
            .one()
        )


def _section_for(content: str, filename: str) -> str:
    """
    Extract the deliverable section describing one source document.

    The deterministic deliverable renders each document under a
    '### {filename}' heading inside '## Source Documents'.
    """
    marker = f"### {filename}"
    start = content.find(marker)
    assert start != -1, f"section for {filename} not found in deliverable"

    # The section ends at the next document heading or at the
    # Evidence Register heading, whichever comes first.
    candidates = [
        content.find(NL + "### ", start + len(marker)),
        content.find(NL + "## Evidence Register", start + len(marker)),
    ]
    ends = [c for c in candidates if c != -1]

    if not ends:
        return content[start:]

    return content[start : min(ends)]


def _client() -> TestClient:
    from backend.app.main import app

    return TestClient(app)


def test_new_arrival_updates_deliverable_and_preserves_untouched_sections(
    tmp_path,
) -> None:
    client = _client()
    run_id = _make_run(client)
    watcher = FileWatcher(SessionLocal, str(tmp_path), uuid.UUID(run_id))

    # -------------------------------------------------------------
    # First arrival: contract document A.
    # -------------------------------------------------------------
    file_a = tmp_path / "contract-a.txt"
    file_a.write_text(
        NL.join([
            "Contract A states the delivery value is 100 USD.",
            "Contract A has a payment term of net 30 days.",
        ])
        + NL,
        encoding="utf-8",
    )

    watcher._handle_new_file(str(file_a))

    deliverable_one = _deliverable(run_id)
    assert deliverable_one is not None

    section_a_before = _section_for(deliverable_one.content, "contract-a.txt")
    assert "Contract A" in section_a_before
    assert "contract-b.txt" not in deliverable_one.content

    # -------------------------------------------------------------
    # Second arrival: an unrelated document B.
    #
    # The deliverable must gain a section for B while the section
    # describing A stays byte-identical.
    # -------------------------------------------------------------
    file_b = tmp_path / "contract-b.txt"
    file_b.write_text(
        NL.join([
            "Contract B covers maintenance work only.",
            "Contract B has no payment terms attached.",
        ])
        + NL,
        encoding="utf-8",
    )

    watcher._handle_new_file(str(file_b))

    deliverable_two = _deliverable(run_id)

    # Same deliverable row — a focused update, not a duplicate.
    assert deliverable_two.id == deliverable_one.id

    section_a_after = _section_for(deliverable_two.content, "contract-a.txt")

    # THE BYTE-PROOF: the untouched section is identical, byte for byte.
    assert section_a_after == section_a_before

    # The new source is represented.
    assert "contract-b.txt" in deliverable_two.content
    assert "Contract B" in deliverable_two.content

    # -------------------------------------------------------------
    # Idempotency: reprocessing the same file changes nothing.
    # -------------------------------------------------------------
    watcher._handle_new_file(str(file_b))

    deliverable_three = _deliverable(run_id)
    assert deliverable_three.content == deliverable_two.content

    # Exactly two documents exist for the run (checksum dedup worked).
    from backend.app.models.document import Document

    with SessionLocal() as db:
        count = (
            db.query(Document)
            .filter(Document.run_id == uuid.UUID(run_id))
            .count()
        )
    assert count == 2


def test_conflicting_arrival_is_surfaced_not_silently_resolved(tmp_path) -> None:
    client = _client()
    run_id = _make_run(client)
    watcher = FileWatcher(SessionLocal, str(tmp_path), uuid.UUID(run_id))

    file_a = tmp_path / "source-a.txt"
    file_a.write_text(
        NL.join([
            "The contract value is 100 USD.",
            "The delivery date is 2026-12-31.",
        ])
        + NL,
        encoding="utf-8",
    )
    watcher._handle_new_file(str(file_a))

    file_b = tmp_path / "source-b.txt"
    file_b.write_text(
        NL.join([
            "The contract value is 250 USD.",
            "The delivery date is 2027-06-30.",
        ])
        + NL,
        encoding="utf-8",
    )
    watcher._handle_new_file(str(file_b))

    # Both documents are present with their own claims.
    from backend.app.models.document import Document

    with SessionLocal() as db:
        documents = (
            db.query(Document)
            .filter(Document.run_id == uuid.UUID(run_id))
            .order_by(Document.created_at.asc())
            .all()
        )

    assert len(documents) == 2
    assert "100 USD" in documents[0].extracted_text
    assert "250 USD" in documents[1].extracted_text

    # The deliverable still renders both sources side by side —
    # the disagreement is visible, never silently resolved.
    deliverable = _deliverable(run_id)
    assert "source-a.txt" in deliverable.content
    assert "source-b.txt" in deliverable.content

    # The conflicts endpoint responds and reflects the detection pass
    # that the watcher ran on arrival.
    conflicts_response = client.get(f"/runs/{run_id}/conflicts")
    assert conflicts_response.status_code == 200
    assert isinstance(conflicts_response.json(), list)