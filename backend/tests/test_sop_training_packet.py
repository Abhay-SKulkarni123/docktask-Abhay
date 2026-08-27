"""
Tests for SOP Training Packet (Task 2, Build 1).

Covers:
  1. SOPRevisionAnalyzer — delta extraction, section ID, revision number, diagram refs
  2. TrainingPacketGenerator — handout, quiz, attestation, no-change variants
  3. SOPTrainingPacketService — multi-role generation, input validation, export
  4. API endpoint — POST /training-packet
"""

from __future__ import annotations

import io
import json
import uuid

from fastapi.testclient import TestClient


OLD_SOP = """\
SOP-401: Cleaning Procedure
Revision 3

1. Purpose
This procedure defines the cleaning steps for production line A.

2. Scope
All operators on Line A.

3. Procedure
3.1 Wear PPE before entering the clean room.
3.2 Rinse all surfaces with water.
3.3 Apply cleaning agent and wait 5 minutes.
3.4 Rinse again and inspect.

4. Frequency
Daily after last shift.
"""

NEW_SOP = """\
SOP-401: Cleaning Procedure
Revision 4

1. Purpose
This procedure defines the cleaning steps for production line A.

2. Scope
All operators and supervisors on Line A.

3. Procedure
3.1 Wear PPE before entering the clean room.
3.2 Rinse all surfaces with water.
3.3 Apply cleaning agent and wait 10 minutes.
3.4 Rinse again and inspect.
3.5 Log the result in the cleaning tracker.

4. Frequency
Twice daily: after lunch and after last shift.
"""

IDENTICAL_SOP = """\
SOP-502: Handling Procedure
Revision 2

1. Purpose
This procedure covers material handling.
"""


def _client() -> TestClient:
    from backend.app.main import app
    return TestClient(app)


# =========================================================================
# 1. SOPRevisionAnalyzer
# =========================================================================

def test_delta_extraction_detects_modifications() -> None:
    """Modified lines must be detected as 'modified' deltas."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    deltas = analyzer.extract_deltas(OLD_SOP, NEW_SOP)

    # There should be at least one modification (e.g., "5 minutes" -> "10 minutes").
    modified = [d for d in deltas if d.change_type == "modified"]
    assert len(modified) >= 1


def test_delta_extraction_detects_additions() -> None:
    """Added lines must be detected as 'added' deltas."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    deltas = analyzer.extract_deltas(OLD_SOP, NEW_SOP)

    added = [d for d in deltas if d.change_type == "added"]
    # New line 3.5 and the frequency change should appear as additions.
    assert len(added) >= 1


def test_delta_extraction_no_changes() -> None:
    """Identical texts produce zero deltas."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    deltas = analyzer.extract_deltas(IDENTICAL_SOP, IDENTICAL_SOP)

    assert deltas == []


def test_section_identification() -> None:
    """Numbered headers like '3.1 Wear PPE' should identify as a section."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    section = analyzer._identify_section("3.1 Wear PPE before entering.")

    assert "3.1" in section


def test_section_identification_markdown_header() -> None:
    """Markdown headers like '## Purpose' should identify as a section."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    section = analyzer._identify_section("## Purpose")

    assert "Purpose" in section


def test_section_identification_fallback() -> None:
    """Plain text without a header pattern falls back to 'General'."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    section = analyzer._identify_section("Just some plain text without structure.")

    assert section == "General"


def test_revision_number_extraction() -> None:
    """Revision number should be extracted from 'Revision 4' pattern."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    rev = analyzer.extract_revision_number(NEW_SOP)

    assert rev == "4"


def test_revision_number_extraction_rev_pattern() -> None:
    """'Rev 2.1' pattern should be extracted."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    rev = analyzer.extract_revision_number("Rev 2.1 of the document")

    assert rev == "2.1"


def test_revision_number_unknown() -> None:
    """Text without a revision pattern returns 'unknown'."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    rev = analyzer.extract_revision_number("No revision info here.")

    assert rev == "unknown"


def test_diagram_reference_extraction() -> None:
    """Figure references and markdown images should be extracted."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    text = (
        "See Figure 1 for details.\n"
        "Refer to Figure 3.2 for the layout.\n"
        "![Flow chart](https://example.com/chart.png)"
    )
    refs = analyzer.extract_diagram_references(text)

    assert "1" in refs
    assert "3.2" in refs
    assert "https://example.com/chart.png" in refs


# =========================================================================
# 2. TrainingPacketGenerator
# =========================================================================

def test_operator_handout_contains_delta_only() -> None:
    """The operator handout must cover only the deltas, not the full SOP."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    assert "Operator Training Handout" in packet.handout_content
    assert "Revision 4" in packet.handout_content
    # Must mention what changed — not reproduce the entire SOP.
    assert "What Changed" in packet.handout_content
    assert "What You Need to Do Differently" in packet.handout_content


def test_supervisor_handout_has_training_notes() -> None:
    """The supervisor handout must include training notes for each delta."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="supervisor",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    assert "Supervisor Training Handout" in packet.handout_content
    assert "Training notes" in packet.handout_content


def test_quiz_questions_count() -> None:
    """Quiz must have at least one question per delta plus a summary question."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    analyzer = SOPRevisionAnalyzer()
    deltas = analyzer.extract_deltas(OLD_SOP, NEW_SOP)

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    # Quiz has questions for each delta (max 5) plus a summary question.
    expected_count = min(len(deltas), 5) + 1
    assert len(packet.quiz_questions) == expected_count


def test_quiz_questions_have_required_fields() -> None:
    """Each quiz question must have 'question', 'answer', and 'type'."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    for q in packet.quiz_questions:
        assert "question" in q
        assert "answer" in q
        assert "type" in q
        assert q["question"]
        assert q["answer"]


def test_attestation_contains_revision() -> None:
    """Attestation must reference the revision number."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    assert "Revision 4" in packet.attestation_content
    assert "Read-and-Understand Attestation" in packet.attestation_content
    assert "Signature" in packet.attestation_content


def test_no_change_handout() -> None:
    """When old and new are identical, the handout must say no changes."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=IDENTICAL_SOP,
        new_sop_text=IDENTICAL_SOP,
        revision_number="2",
    )

    assert "No changes were detected" in packet.handout_content
    assert "No retraining is required" in packet.handout_content


def test_no_change_quiz() -> None:
    """When no changes, quiz must have a yes/no question about changes."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=IDENTICAL_SOP,
        new_sop_text=IDENTICAL_SOP,
        revision_number="2",
    )

    assert len(packet.quiz_questions) == 2
    assert packet.quiz_questions[0]["type"] == "yes_no"
    assert packet.quiz_questions[0]["answer"] == "No"


def test_diagram_url_embedded_in_handout() -> None:
    """If a diagram URL is provided, it should appear in the handout."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
        diagram_url="https://example.com/procedure.png",
    )

    assert "https://example.com/procedure.png" in packet.handout_content
    assert packet.diagram_url == "https://example.com/procedure.png"


def test_revision_number_from_text() -> None:
    """If no revision_number is passed, it should be extracted from the text."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="operator",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
    )

    # NEW_SOP contains "Revision 4"
    assert packet.revision_number == "4"


def test_empty_old_text_raises() -> None:
    """Empty old SOP text must raise ValueError."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    try:
        gen.generate_packet(
            role="operator",
            old_sop_text="",
            new_sop_text=NEW_SOP,
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "old_sop_text" in str(e)


def test_empty_new_text_raises() -> None:
    """Empty new SOP text must raise ValueError."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    try:
        gen.generate_packet(
            role="operator",
            old_sop_text=OLD_SOP,
            new_sop_text="",
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "new_sop_text" in str(e)


def test_unknown_role_falls_back_to_operator() -> None:
    """Unknown role should fall back to operator config without crashing."""
    from backend.app.services.sop_training_packet import TrainingPacketGenerator

    gen = TrainingPacketGenerator()
    packet = gen.generate_packet(
        role="nonexistent_role",
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    # Should use operator config as fallback.
    assert "Operator Training Handout" in packet.handout_content


# =========================================================================
# 3. SOPTrainingPacketService
# =========================================================================

def test_multi_role_generation() -> None:
    """Default roles should include both operator and supervisor."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    service = SOPTrainingPacketService()
    packets = service.generate_training_packet(
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
    )

    assert "operator" in packets
    assert "supervisor" in packets
    assert packets["operator"].handout_content != packets["supervisor"].handout_content


def test_custom_roles() -> None:
    """Only the requested roles should be generated."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    service = SOPTrainingPacketService()
    packets = service.generate_training_packet(
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
        roles=["operator"],
    )

    assert list(packets.keys()) == ["operator"]


def test_service_empty_text_raises() -> None:
    """Service-level validation must reject empty text."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    service = SOPTrainingPacketService()
    try:
        service.generate_training_packet(
            old_sop_text="  ",
            new_sop_text=NEW_SOP,
        )
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


def test_export_raises_without_api_key() -> None:
    """Export without a SuperDocs API key must raise SuperDocsError."""
    from backend.app.services.sop_training_packet import (
        SOPTrainingPacketService,
        SuperDocsError,
    )

    service = SOPTrainingPacketService()
    packets = service.generate_training_packet(
        old_sop_text=OLD_SOP,
        new_sop_text=NEW_SOP,
        revision_number="4",
        roles=["operator"],
    )

    try:
        service.export_to_superdocs(packets, superdocs_client=None)
        assert False, "Should have raised SuperDocsError"
    except SuperDocsError as e:
        assert "API key" in str(e)


# =========================================================================
# 4. API endpoint — POST /training-packet
# =========================================================================

def test_training_packet_endpoint_returns_200() -> None:
    """POST /training-packet with valid payload returns 200."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "packets" in data
    assert "delta_count" in data
    assert "revision_number" in data
    assert data["revision_number"] == "4"


def test_training_packet_endpoint_returns_roles() -> None:
    """Default endpoint call should return both operator and supervisor packets."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
        },
    )

    data = response.json()
    roles = {p["role"] for p in data["packets"]}
    assert "operator" in roles
    assert "supervisor" in roles


def test_training_packet_endpoint_custom_roles() -> None:
    """Passing roles=["operator"] should return only the operator packet."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
            "roles": ["operator"],
        },
    )

    data = response.json()
    assert len(data["packets"]) == 1
    assert data["packets"][0]["role"] == "operator"


def test_training_packet_endpoint_no_changes() -> None:
    """Identical texts should return delta_count=0 and the no-change handout."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": IDENTICAL_SOP,
            "new_sop_text": IDENTICAL_SOP,
            "revision_number": "2",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["delta_count"] == 0
    handout = data["packets"][0]["handout_content"]
    assert "No changes were detected" in handout


def test_training_packet_endpoint_empty_text_422() -> None:
    """Empty text must return 422 (Pydantic validation error)."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": "",
            "new_sop_text": NEW_SOP,
        },
    )

    assert response.status_code == 422


def test_training_packet_endpoint_quiz_questions() -> None:
    """Each packet must include quiz questions with required fields."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
        },
    )

    data = response.json()
    for packet in data["packets"]:
        assert len(packet["quiz_questions"]) >= 1
        for q in packet["quiz_questions"]:
            assert "question" in q
            assert "answer" in q
            assert "type" in q


def test_training_packet_endpoint_attestation() -> None:
    """Each packet must include attestation content with signature block."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
        },
    )

    data = response.json()
    for packet in data["packets"]:
        assert "Signature" in packet["attestation_content"]
        assert "Revision 4" in packet["attestation_content"]


def test_training_packet_endpoint_diagram_url() -> None:
    """Passing a diagram_url should embed it in the handout."""
    client = _client()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
            "diagram_url": "https://example.com/fig.png",
        },
    )

    data = response.json()
    for packet in data["packets"]:
        assert "https://example.com/fig.png" in packet["handout_content"]


def test_training_packet_endpoint_delta_count_matches() -> None:
    """The delta_count in the response must match the actual number of changes."""
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    client = _client()
    analyzer = SOPRevisionAnalyzer()

    response = client.post(
        "/training-packet",
        json={
            "old_sop_text": OLD_SOP,
            "new_sop_text": NEW_SOP,
            "revision_number": "4",
        },
    )

    data = response.json()
    expected = len(analyzer.extract_deltas(OLD_SOP, NEW_SOP))
    assert data["delta_count"] == expected
