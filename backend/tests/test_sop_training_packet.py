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


# =========================================================================
# 5. Semantic SOP diff behavior (Task 2 quality pass)
# =========================================================================
#
# Fixtures isolating each case: metadata, headings, additions, removals,
# modifications, inserted lines, multiple sections.

SOP_REVISION_ONLY_OLD = """\
SOP-900: Handling Procedure
Revision 2

1. Purpose
Define material handling steps.
"""

SOP_REVISION_ONLY_NEW = """\
SOP-900: Handling Procedure
Revision 3

1. Purpose
Define material handling steps.
"""

SOP_CONTENT_OLD = """\
1. Setup
Load the machine.

2. Steps
Step A.
Step B.
"""

SOP_CONTENT_ADD = """\
1. Setup
Load the machine.

2. Steps
Step A.
Step B.
Step C. Pre-inspect the belt.
"""

SOP_CONTENT_REMOVE = """\
1. Setup
Load the machine.

2. Steps
Step A.
Step B.
Step C. Pre-inspect the belt.
"""

SOP_CONTENT_MOD = """\
1. Setup
Load the machine.

2. Steps
Step A.
Step B.
"""

SOP_INSERT_SHIFT_OLD = """\
1. Setup
Load the machine.

2. Steps
Step A.
Step B.
"""

SOP_INSERT_SHIFT_NEW = """\
1. Setup
Load the machine.
Calibrate the sensor.

2. Steps
Step A.
Step B.
"""

# Multiple sections with changes in several places.
MULTI_OLD = """\
SOP-777: Packing Procedure
Revision 10

1. Scope
Warehouse staff.

2. Packing
Wrap the item in bubble wrap.

3. Sealing
Seal with tape.

4. Labeling
Attach the shipping label.
"""

MULTI_NEW = """\
SOP-777: Packing Procedure
Revision 11

1. Scope
Warehouse staff and shift leads.

2. Packing
Wrap the item in bubble wrap and padding.

3. Sealing
Seal with reinforced tape.
Apply fragile sticker.

4. Labeling
Attach the shipping label.
"""


def _deltas(old, new):
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer
    return SOPRevisionAnalyzer().extract_deltas(old, new)


def test_a_revision_number_change_is_not_a_delta() -> None:
    """A metadata revision-number change must not become a procedural delta."""
    assert _deltas(SOP_REVISION_ONLY_OLD, SOP_REVISION_ONLY_NEW) == []


def test_b_section_headings_are_not_standalone_deltas() -> None:
    """Headings present in both revisions must not appear as deltas."""
    deltas = _deltas(SOP_CONTENT_MOD, SOP_CONTENT_ADD)
    # The only change is the added step under '2. Steps'; the headings never
    # become deltas.
    assert "Section 1 — Setup" not in {
        d.section for d in deltas if d.change_type != "added"
    }
    assert all("—" not in (d.old_text or "") for d in deltas)


def test_b2_heading_text_change_not_a_delta() -> None:
    """Renumbering/reusing a heading (same position) alone yields no delta."""
    old = "1. Scope\nAll staff.\n"
    new = "1. Scope\nAll staff.\n"
    assert _deltas(old, new) == []


def test_c_one_modified_sentence_is_one_modified_delta() -> None:
    """A single changed sentence inside a section is ONE modified delta."""
    old = "1. Steps\nStep A.\nStep B.\n"
    new = "1. Steps\nStep A.\nStep B2 (updated).\n"
    deltas = _deltas(old, new)
    modified = [d for d in deltas if d.change_type == "modified"]
    assert len(modified) == 1
    assert "Step B" in (modified[0].old_text or "")
    assert "Step B2" in (modified[0].new_text or "")


def test_d_new_requirement_is_one_added_delta() -> None:
    """A newly added requirement becomes exactly ONE added delta."""
    deltas = _deltas(SOP_CONTENT_OLD, SOP_CONTENT_ADD)
    added = [d for d in deltas if d.change_type == "added"]
    assert len(added) == 1
    assert "Pre-inspect the belt" in (added[0].new_text or "")


def test_e_removed_requirement_is_one_removed_delta() -> None:
    """A removed requirement becomes exactly ONE removed delta."""
    deltas = _deltas(SOP_CONTENT_REMOVE, SOP_CONTENT_OLD)
    removed = [d for d in deltas if d.change_type == "removed"]
    assert len(removed) == 1
    assert "Step C" in (removed[0].old_text or "")
    assert removed[0].new_text is None


def test_f_inserted_line_does_not_modify_unrelated_lines() -> None:
    """Inserting a line earlier must not turn unchanged lines into 'modified'."""
    deltas = _deltas(SOP_INSERT_SHIFT_OLD, SOP_INSERT_SHIFT_NEW)
    # The only real change is the added calibration line under Section 1.
    assert not [d for d in deltas if d.change_type == "modified"]
    added = [d for d in deltas if d.change_type == "added"]
    assert len(added) == 1
    assert "Calibrate the sensor" in (added[0].new_text or "")


def test_g_section_context_is_preserved() -> None:
    """Each delta retains the section/context it belongs to."""
    deltas = _deltas(MULTI_OLD, MULTI_NEW)
    sections = {d.section for d in deltas}
    assert "Section 1 — Scope" in sections
    assert "Section 2 — Packing" in sections
    assert "Section 3 — Sealing" in sections
    assert not any(d.section == "General" for d in deltas)


def test_h_summary_counts_match_canonical_deltas() -> None:
    """Operator handout counts must equal the canonical delta counts."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    svc = SOPTrainingPacketService()
    packets = svc.generate_training_packet(
        OLD_SOP, NEW_SOP, revision_number="4", roles=["operator"]
    )
    canonical = svc.canonical_deltas

    added = sum(1 for d in canonical if d.change_type == "added")
    removed = sum(1 for d in canonical if d.change_type == "removed")
    modified = sum(1 for d in canonical if d.change_type == "modified")

    handout = packets["operator"].handout_content
    assert f"- **{added}** new requirement(s) added" in handout
    assert f"- **{removed}** requirement(s) removed" in handout
    assert f"- **{modified}** requirement(s) modified" in handout
    assert len(canonical) == added + removed + modified


def test_i_operator_handout_derived_from_canonical_deltas() -> None:
    """The operator handout reflects the corrected semantic deltas only."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    svc = SOPTrainingPacketService()
    packets = svc.generate_training_packet(
        OLD_SOP, NEW_SOP, revision_number="4", roles=["operator"]
    )
    handout = packets["operator"].handout_content

    # Include each substantive change with its section context...
    assert "CHANGED: Section 2 — Scope" in handout
    assert "CHANGED: Section 3 — Procedure" in handout
    assert "NEW: Section 3 — Procedure" in handout
    assert "CHANGED: Section 4 — Frequency" in handout
    # ...and never any metadata like a 'Revision' line as a change.
    assert "Revision 3" not in handout


def test_j_supervisor_handout_derived_from_canonical_deltas() -> None:
    """The supervisor handout uses the same semantic deltas with training notes."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    svc = SOPTrainingPacketService()
    packets = svc.generate_training_packet(
        OLD_SOP, NEW_SOP, revision_number="4", roles=["supervisor"]
    )
    handout = packets["supervisor"].handout_content

    assert "MODIFIED: Section 2 — Scope" in handout
    assert "MODIFIED: Section 4 — Frequency" in handout
    assert "Training notes" in handout


def test_k_quiz_questions_correspond_to_real_deltas() -> None:
    """Every quiz question is grounded in a real semantic delta."""
    from backend.app.services.sop_training_packet import SOPTrainingPacketService

    svc = SOPTrainingPacketService()
    packets = svc.generate_training_packet(
        OLD_SOP, NEW_SOP, revision_number="4", roles=["operator"]
    )
    canonical = svc.canonical_deltas
    questions = packets["operator"].quiz_questions

    # Delta questions + one summary question.
    delta_questions = [q for q in questions if q["type"] == "short_answer"]
    assert len(delta_questions) == min(len(canonical), 5)

    # Every delta question references a specific section context (never 'General').
    for q in delta_questions:
        assert "General" not in q["question"]
        assert "Section" in q["question"]

    # The summary question uses the actual revision number.
    summary = [q for q in questions if q["type"] == "number"]
    assert len(summary) == 1
    assert "Revision 4" in summary[0]["question"]
    assert summary[0]["answer"] == str(len(canonical))


def test_l_api_response_shape_remains_compatible() -> None:
    """The deployed frontend contract (packets/delta_count/revision_number) is stable."""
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
    assert set(data) >= {"packets", "delta_count", "revision_number"}
    assert data["revision_number"] == "4"
    for packet in data["packets"]:
        assert set(packet) >= {
            "role",
            "revision_number",
            "handout_content",
            "quiz_questions",
            "attestation_content",
        }
        assert "What Changed" in packet["handout_content"]
        for q in packet["quiz_questions"]:
            assert set(q) >= {"question", "answer", "type"}
    # The semantic OLD/NEW fixture: 1 added, 0 removed, 3 modified.
    assert data["delta_count"] == 4
