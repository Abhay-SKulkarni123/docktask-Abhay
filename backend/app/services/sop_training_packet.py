"""
SOP-Revision Training Packet Generator (Task 2, Build 1).

When a controlled SOP is revised, every affected operator needs a
training handout, a short assessment, and a read-and-understand
attestation record.

This tool:
  1. Compares the new SOP revision against the superseded one
  2. Extracts what actually changed (deltas only)
  3. Generates a role-specific training handout covering only the deltas
  4. Generates a quiz based on the deltas
  5. Generates a signature-block attestation form on the site template
  6. Embeds the relevant procedure diagram
  7. Exports as one PDF per role with the revision number in the header

Built ON SuperDocs: uses the SuperDocs API for document editing and export.
"""

from __future__ import annotations

import difflib
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from backend.app.services.superdocs_client import (
    SuperDocsClient,
    SuperDocsError,
    get_superdocs_client,
)

logger = logging.getLogger(__name__)


# Lines that are SOP document metadata (revision, version, document id,
# effective date, ownership/approval, etc.) rather than procedural content.
# These never become training deltas on their own — the revision number is
# shown in the packet header instead.
_METADATA_LINE_RE = re.compile(
    r"^\s*(?:revision|rev|version|document\s+id|doc\s+id|effective\s+date|"
    r"owner|approved\s+by|approval|issue\s+date|status|date)\b.*$",
    re.IGNORECASE,
)

# Section headings that provide structure/context for the content that follows.
# A top-level numbered heading looks like "1. Purpose", "4. Frequency".
_TOP_LEVEL_HEADING_RE = re.compile(r"^\s*(\d+)\s*\.\s+(.+?)\s*$")
# A markdown heading looks like "## Purpose", "### Cleaning Procedure".
_MD_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(.+?)\s*$")


@dataclass
class SOPDelta:
    """A single change between SOP revisions."""
    section: str
    old_text: str | None
    new_text: str | None
    change_type: str  # "added", "removed", "modified"
    line_number: int | None = None


@dataclass
class TrainingPacket:
    """A complete training packet for a role."""
    role: str
    handout_content: str
    quiz_questions: list[dict[str, Any]]
    attestation_content: str
    revision_number: str
    diagram_url: str | None = None


class SOPRevisionAnalyzer:
    """
    Compares two SOP revisions and extracts the deltas.
    """

    def __init__(self) -> None:
        pass

    def extract_deltas(
        self,
        old_text: str,
        new_text: str,
    ) -> list[SOPDelta]:
        """
        Extract the semantic differences between two SOP versions.

        Documents are first split into sections by their headings; content is
        compared *within* the matching section using line alignment, so a line
        that merely shifts position (because content was inserted/removed
        elsewhere) is never reported as a change to unrelated content.

        The following are excluded from the training deltas:
          - document metadata (revision number, document id, owner, ...) which
            is surfaced via the packet header rather than as a procedural
            change,
          - section headings (they provide context, not standalone changes),
          - blank lines / formatting.

        Contiguous line changes inside one section are merged into a single
        semantic delta (added / removed / modified) with the section as
        context.
        """
        old_sections = self._parse_sections(old_text)
        new_sections = self._parse_sections(new_text)

        old_by_num = {sec["num"]: sec for sec in old_sections}
        new_by_num = {sec["num"]: sec for sec in new_sections}

        # A stable document order: prefer the new revision's order, but keep
        # any removed-only section at roughly its original position.
        old_index = {sec["num"]: i for i, sec in enumerate(old_sections)}
        new_index = {sec["num"]: i for i, sec in enumerate(new_sections)}

        sections = list(old_by_num.keys() | new_by_num.keys())
        sections.sort(
            key=lambda num: new_index.get(num, float("inf")),
        )
        removed_only = [num for num in sections if num not in new_by_num]

        deltas: list[SOPDelta] = []

        for num in sections:
            os_ = old_by_num.get(num)
            ns_ = new_by_num.get(num)
            title = (ns_ or os_)["title"]

            if os_ is None:
                # Entire section added in the new revision.
                content = "\n".join(ns_["content"]) or None
                deltas.append(SOPDelta(
                    section=self._section_label(num, title),
                    old_text=None,
                    new_text=content,
                    change_type="added",
                ))
            elif ns_ is None:
                # Entire section removed in the new revision.
                content = "\n".join(os_["content"]) or None
                deltas.append(SOPDelta(
                    section=self._section_label(num, title),
                    old_text=content,
                    new_text=None,
                    change_type="removed",
                ))
            else:
                deltas.extend(self._diff_section(num, os_, ns_))

        # Move removed-only sections back to their old document position so the
        # delta list reads in document order regardless of the new layout.
        deltas.sort(
            key=lambda d: (
                new_index.get(self._num_from_label(d.section), float("inf")),
                old_index.get(self._num_from_label(d.section), float("inf")),
            )
        )

        return deltas

    @staticmethod
    def _num_from_label(section: str) -> str | None:
        """Recover a section number from a formatted label like 'Section 3 — x'."""
        match = re.match(r"Section\s+(\d+)\s*—", section)
        return match.group(1) if match else None

    def _parse_sections(self, text: str) -> list[dict[str, Any]]:
        """Split SOP text into ordered sections with their content lines.

        Returns a list of ``{"num", "title", "content"}`` where ``num`` is the
        top-level heading number (``None`` for a preamble before the first
        heading) and ``content`` is the list of non-blank, non-metadata
        procedure lines under that heading.
        """
        sections: list[dict[str, Any]] = []
        current: dict[str, Any] = {"num": None, "title": "", "content": []}

        def flush() -> None:
            if current["num"] is not None or current["content"]:
                sections.append(current)
            return None

        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue  # ignore blank lines / formatting
            md = _MD_HEADING_RE.match(line)
            top = _TOP_LEVEL_HEADING_RE.match(line)
            if md:
                flush()
                current = {
                    "num": None,
                    "title": md.group(1).strip().rstrip("."),
                    "content": [],
                }
            elif top:
                flush()
                current = {
                    "num": top.group(1),
                    "title": top.group(2).strip().rstrip("."),
                    "content": [],
                }
            elif _METADATA_LINE_RE.match(line):
                continue  # skip metadata (revision, owner, ...)
            else:
                current["content"].append(line)
        flush()

        return sections

    def _diff_section(
        self,
        num: str | None,
        os_: dict[str, Any],
        ns_: dict[str, Any],
    ) -> list[SOPDelta]:
        """Diff the procedure lines inside one matched section.

        Uses ``difflib.SequenceMatcher`` alignment so inserted/removed lines
        elsewhere in the section do not turn unchanged lines into false
        "modified" deltas. Contiguous line edits are folded into a single
        semantic delta.
        """
        old_lines = os_["content"]
        new_lines = ns_["content"]
        label = self._section_label(num, ns_["title"])

        matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
        out: list[SOPDelta] = []
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            old_blk = old_lines[i1:i2]
            new_blk = new_lines[j1:j2]
            if tag == "replace":
                out.append(SOPDelta(
                    section=label,
                    old_text="\n".join(old_blk) if old_blk else None,
                    new_text="\n".join(new_blk) if new_blk else None,
                    change_type="modified",
                ))
            elif tag == "delete":
                out.append(SOPDelta(
                    section=label,
                    old_text="\n".join(old_blk) if old_blk else None,
                    new_text=None,
                    change_type="removed",
                ))
            elif tag == "insert":
                out.append(SOPDelta(
                    section=label,
                    old_text=None,
                    new_text="\n".join(new_blk) if new_blk else None,
                    change_type="added",
                ))
        return out

    def _section_label(self, num: str | None, title: str) -> str:
        """Format a human section label for a delta, preserving context."""
        if num is not None:
            if title:
                return f"Section {num} — {title}"
            return f"Section {num}"
        # Preamble content (before any heading) genuinely has no section.
        return title or "General"

    def _identify_section(self, line: str) -> str:
        """Try to identify which section a line belongs to."""
        # Look for section headers (e.g., "1.2.3", "Section 3", etc.)
        header_match = re.match(
            r"^(\d+(?:\.\d+)*)\.?\s+(.+)$", line.strip()
        )
        if header_match:
            return f"Section {header_match.group(1)}: {header_match.group(2)}"

        # Look for common SOP section patterns
        for pattern in [
            r"^##\s+(.+)$",
            r"^###\s+(.+)$",
            r"^(\d+)\.\s+(.+)$",
        ]:
            match = re.match(pattern, line.strip())
            if match:
                return match.group(1) if match.lastindex == 1 else match.group(2)

        return "General"

    def extract_revision_number(self, text: str) -> str:
        """Extract the revision number from SOP text."""
        # Look for common revision patterns
        patterns = [
            r"Revision\s+(?:Number\s+)?([A-Z]?\d+(?:\.\d+)?)",
            r"Rev\s+([A-Z]?\d+(?:\.\d+)?)",
            r"Version\s+([A-Z]?\d+(?:\.\d+)?)",
            r"Document\s+ID[:\s]+(\S+)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        return "unknown"

    def extract_diagram_references(self, text: str) -> list[str]:
        """Extract references to diagrams/figures in the SOP."""
        patterns = [
            r"(?:Figure|Fig\.|Diagram)\s+(\d+(?:\.\d+)?)",
            r"(?:Image|Photo)\s+(\d+(?:\.\d+)?)",
            r"![^\]]*\]\(([^)]+)\)",
        ]

        references: list[str] = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            references.extend(matches)

        return references


class TrainingPacketGenerator:
    """
    Generates role-specific training packets from SOP deltas.
    """

    ROLES = {
        "operator": {
            "title": "Operator Training Handout",
            "focus": "What you need to DO differently",
            "detail_level": "high",
        },
        "supervisor": {
            "title": "Supervisor Training Handout",
            "focus": "What you need to OVERSEE and TRAIN",
            "detail_level": "comprehensive",
        },
    }

    def __init__(self) -> None:
        self._analyzer = SOPRevisionAnalyzer()

    def generate_packet(
        self,
        role: str,
        old_sop_text: str,
        new_sop_text: str,
        revision_number: str | None = None,
        diagram_url: str | None = None,
        deltas: list[SOPDelta] | None = None,
    ) -> TrainingPacket:
        """
        Generate a complete training packet for a specific role.

        The handout covers ONLY the deltas, not the full SOP.  ``deltas`` may
        be supplied by the caller so every role and the summary counts are
        derived from the SAME canonical revision comparison; when omitted it is
        computed here from ``old_sop_text`` / ``new_sop_text``.
        """
        if not old_sop_text.strip():
            raise ValueError("old_sop_text must not be empty")
        if not new_sop_text.strip():
            raise ValueError("new_sop_text must not be empty")
        if role not in self.ROLES:
            logger.warning(
                "Unknown role '%s'; falling back to 'operator' config", role
            )

        if revision_number is None:
            revision_number = self._analyzer.extract_revision_number(new_sop_text)

        if deltas is None:
            deltas = self._analyzer.extract_deltas(old_sop_text, new_sop_text)

        if not deltas:
            # No changes detected
            handout = self._generate_no_change_handout(
                role, revision_number, diagram_url
            )
            quiz = self._generate_no_change_quiz(role)
            attestation = self._generate_attestation(role, revision_number)

            return TrainingPacket(
                role=role,
                handout_content=handout,
                quiz_questions=quiz,
                attestation_content=attestation,
                revision_number=revision_number,
                diagram_url=diagram_url,
            )

        # Generate role-specific handout
        handout = self._generate_handout(
            role, deltas, revision_number, diagram_url
        )

        # Generate quiz based on deltas
        quiz = self._generate_quiz(role, deltas, revision_number)

        # Generate attestation form
        attestation = self._generate_attestation(role, revision_number)

        return TrainingPacket(
            role=role,
            handout_content=handout,
            quiz_questions=quiz,
            attestation_content=attestation,
            revision_number=revision_number,
            diagram_url=diagram_url,
        )

    def _generate_handout(
        self,
        role: str,
        deltas: list[SOPDelta],
        revision_number: str,
        diagram_url: str | None,
    ) -> str:
        """Generate the role-specific handout content."""
        role_config = self.ROLES.get(role, self.ROLES["operator"])

        lines: list[str] = []

        # Header with revision number
        lines.append(f"# {role_config['title']}")
        lines.append(f"## Revision {revision_number}")
        lines.append("")
        lines.append(f"**Focus:** {role_config['focus']}")
        lines.append("")

        # Embed diagram if available
        if diagram_url:
            lines.append(f"![Procedure Diagram]({diagram_url})")
            lines.append("")

        # Summary of changes
        added = [d for d in deltas if d.change_type == "added"]
        removed = [d for d in deltas if d.change_type == "removed"]
        modified = [d for d in deltas if d.change_type == "modified"]

        lines.append("## What Changed")
        lines.append("")
        lines.append(f"- **{len(added)}** new requirement(s) added")
        lines.append(f"- **{len(removed)}** requirement(s) removed")
        lines.append(f"- **{len(modified)}** requirement(s) modified")
        lines.append("")

        # Role-specific content
        if role == "operator":
            lines.append("## What You Need to Do Differently")
            lines.append("")
            for delta in deltas:
                if delta.change_type == "added":
                    lines.append(f"### NEW: {delta.section}")
                    lines.append(f"{delta.new_text}")
                    lines.append("")
                elif delta.change_type == "modified":
                    lines.append(f"### CHANGED: {delta.section}")
                    lines.append(f"**Before:** {delta.old_text}")
                    lines.append(f"**After:** {delta.new_text}")
                    lines.append("")
                elif delta.change_type == "removed":
                    lines.append(f"### REMOVED: {delta.section}")
                    lines.append(f"~~{delta.old_text}~~")
                    lines.append("")

        elif role == "supervisor":
            lines.append("## What You Need to Oversee and Train")
            lines.append("")
            for delta in deltas:
                lines.append(f"### {delta.change_type.upper()}: {delta.section}")
                if delta.old_text:
                    lines.append(f"**Previous:** {delta.old_text}")
                if delta.new_text:
                    lines.append(f"**New:** {delta.new_text}")
                lines.append("")
                lines.append(f"**Training notes:** Ensure all operators are "
                           f"trained on this {delta.change_type}.")
                lines.append("")

        # Action items
        lines.append("## Action Items")
        lines.append("")
        lines.append("1. Read this handout carefully")
        lines.append("2. Review the procedure diagram")
        lines.append("3. Complete the quiz")
        lines.append("4. Sign the attestation below")
        lines.append("")

        return "\n".join(lines)

    def _generate_quiz(
        self,
        role: str,
        deltas: list[SOPDelta],
        revision_number: str,
    ) -> list[dict[str, Any]]:
        """Generate quiz questions grounded in the actual semantic deltas."""
        questions: list[dict[str, Any]] = []

        for delta in deltas[:5]:  # Max 5 delta questions
            if delta.change_type == "added":
                question = f"What new requirement was added in {delta.section}?"
                answer = delta.new_text or "See the handout"
            elif delta.change_type == "modified":
                question = f"What is the new requirement in {delta.section}?"
                answer = delta.new_text or "See the handout"
            elif delta.change_type == "removed":
                question = f"What requirement was removed from {delta.section}?"
                answer = delta.old_text or "See the handout"
            else:
                continue

            questions.append({
                "question": question,
                "answer": answer,
                "type": "short_answer",
            })

        # Add a summary question about the total number of changes.
        questions.append({
            "question": (
                f"How many requirements changed in Revision {revision_number}?"
            ),
            "answer": str(len(deltas)),
            "type": "number",
        })

        return questions

    def _generate_no_change_quiz(self, role: str) -> list[dict[str, Any]]:
        """Generate a quiz when no changes were detected."""
        return [
            {
                "question": "Were there any changes in this revision?",
                "answer": "No",
                "type": "yes_no",
            },
            {
                "question": "What should you do when there are no changes?",
                "answer": "No retraining is required for this revision.",
                "type": "short_answer",
            },
        ]

    def _generate_no_change_handout(
        self,
        role: str,
        revision_number: str,
        diagram_url: str | None,
    ) -> str:
        """Generate a handout when no changes were detected."""
        role_config = self.ROLES.get(role, self.ROLES["operator"])

        lines: list[str] = []
        lines.append(f"# {role_config['title']}")
        lines.append(f"## Revision {revision_number}")
        lines.append("")
        lines.append(f"**Focus:** {role_config['focus']}")
        lines.append("")

        if diagram_url:
            lines.append(f"![Procedure Diagram]({diagram_url})")
            lines.append("")

        lines.append("## What Changed")
        lines.append("")
        lines.append("No changes were detected in this revision.")
        lines.append("")
        lines.append("## Action Items")
        lines.append("")
        lines.append("1. No retraining is required for this revision.")
        lines.append("2. Sign the attestation below to confirm review.")
        lines.append("")

        return "\n".join(lines)

    def _generate_attestation(
        self,
        role: str,
        revision_number: str,
    ) -> str:
        """Generate the signature-block attestation form."""
        role_label = role.capitalize()

        return f"""# Read-and-Understand Attestation

**Document:** Standard Operating Procedure
**Revision:** {revision_number}
**Role:** {role_label}

I, the undersigned, acknowledge that I have read, understand, and
have been trained on the changes described in this training packet
for Revision {revision_number} of the SOP.

I understand that these changes are effective immediately and that
I am responsible for complying with the updated procedure.

---

**Signature:** _________________________ **Date:** ___________

**Print Name:** _________________________

**Employee ID:** _________________________

**Supervisor Signature:** _________________________ **Date:** ___________

---

*This attestation is a controlled document. Retain for audit purposes.*
"""


class SOPTrainingPacketService:
    """
    High-level service that orchestrates the full SOP training packet
    generation flow, optionally using the SuperDocs API for document
    editing and export.
    """

    def __init__(self) -> None:
        self._generator = TrainingPacketGenerator()

    def generate_training_packet(
        self,
        old_sop_text: str,
        new_sop_text: str,
        revision_number: str | None = None,
        diagram_url: str | None = None,
        roles: list[str] | None = None,
    ) -> dict[str, TrainingPacket]:
        """
        Generate training packets for all specified roles.

        The revision is compared ONCE and the resulting canonical delta list
        is shared by every role packet, their summary counts, and the quiz —
        so the operator handout, supervisor handout, and API ``delta_count``
        always agree.

        Returns a dict mapping role name to TrainingPacket.
        """
        if not old_sop_text.strip():
            raise ValueError("old_sop_text must not be empty")
        if not new_sop_text.strip():
            raise ValueError("new_sop_text must not be empty")

        if roles is None:
            roles = list(self._generator.ROLES.keys())

        # Single canonical revision comparison used across all role packets.
        self._last_deltas = self._generator._analyzer.extract_deltas(
            old_sop_text, new_sop_text
        )

        packets: dict[str, TrainingPacket] = {}

        for role in roles:
            packet = self._generator.generate_packet(
                role=role,
                old_sop_text=old_sop_text,
                new_sop_text=new_sop_text,
                revision_number=revision_number,
                diagram_url=diagram_url,
                deltas=self._last_deltas,
            )
            packets[role] = packet

        return packets

    @property
    def canonical_deltas(self) -> list[SOPDelta]:
        """The canonical delta list for the most recent comparison."""
        return list(getattr(self, "_last_deltas", []))

    def export_to_superdocs(
        self,
        packets: dict[str, TrainingPacket],
        superdocs_client: SuperDocsClient | None = None,
    ) -> dict[str, str]:
        """
        Export training packets to SuperDocs as PDF documents.

        Each role gets its own document with the revision number in
        the running header.

        Returns a dict mapping role to SuperDocs document_id.
        """
        if superdocs_client is None:
            superdocs_client = get_superdocs_client()

        if superdocs_client is None:
            raise SuperDocsError(
                "SuperDocs API key not configured. "
                "Cannot export to SuperDocs."
            )

        results: dict[str, str] = {}

        for role, packet in packets.items():
            # Combine handout, quiz, and attestation into one document
            full_content = self._combine_packet(packet)

            # Upload to SuperDocs
            upload_result = superdocs_client.upload_document(
                filename=f"SOP_Training_{role}_{packet.revision_number}.pdf",
                content=full_content.encode("utf-8"),
                mime_type="text/markdown",
            )

            # Send edit instruction to format as PDF with header
            instruction = (
                f"Format this as a professional training document. "
                f"Add the revision number '{packet.revision_number}' "
                f"in the running header. "
                f"Ensure the handout, quiz, and attestation are "
                f"clearly separated with page breaks."
            )

            edit_result = superdocs_client.send_edit(
                document_id=upload_result.document_id,
                instruction=instruction,
            )

            # Approve the changes
            superdocs_client.approve_changes(
                document_id=upload_result.document_id,
                revision_id=edit_result.revision_id,
            )

            # Export as PDF
            export_result = superdocs_client.export_document(
                document_id=upload_result.document_id,
                format="pdf",
            )

            results[role] = upload_result.document_id

            logger.info(
                "Exported training packet for role '%s' to SuperDocs "
                "document %s",
                role,
                upload_result.document_id,
            )

        return results

    def _combine_packet(self, packet: TrainingPacket) -> str:
        """Combine handout, quiz, and attestation into one document."""
        parts: list[str] = []

        parts.append(packet.handout_content)
        parts.append("\n\n---\n\n")

        # Quiz section
        parts.append("# Quiz")
        parts.append("")
        for i, q in enumerate(packet.quiz_questions, 1):
            parts.append(f"## Question {i}")
            parts.append(f"{q['question']}")
            parts.append("")
            parts.append(f"**Answer:** {q['answer']}")
            parts.append("")

        parts.append("\n\n---\n\n")
        parts.append(packet.attestation_content)

        return "\n".join(parts)
