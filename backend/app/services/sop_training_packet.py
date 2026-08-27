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
        Extract the differences between two SOP versions.

        Uses a line-by-line diff to identify added, removed, and
        modified sections.
        """
        old_lines = old_text.splitlines()
        new_lines = new_text.splitlines()

        deltas: list[SOPDelta] = []

        # Simple diff: find lines that differ
        max_lines = max(len(old_lines), len(new_lines))

        for i in range(max_lines):
            old_line = old_lines[i] if i < len(old_lines) else None
            new_line = new_lines[i] if i < len(new_lines) else None

            if old_line != new_line:
                # Determine change type
                if old_line is None:
                    change_type = "added"
                elif new_line is None:
                    change_type = "removed"
                else:
                    change_type = "modified"

                # Try to identify the section
                section = self._identify_section(new_line or old_line or "")

                deltas.append(SOPDelta(
                    section=section,
                    old_text=old_line,
                    new_text=new_line,
                    change_type=change_type,
                    line_number=i + 1,
                ))

        return deltas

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
    ) -> TrainingPacket:
        """
        Generate a complete training packet for a specific role.

        The handout covers ONLY the deltas, not the full SOP.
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
        quiz = self._generate_quiz(role, deltas)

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
    ) -> list[dict[str, Any]]:
        """Generate quiz questions based on the deltas."""
        questions: list[dict[str, Any]] = []

        for i, delta in enumerate(deltas[:5]):  # Max 5 questions
            if delta.change_type == "added":
                question = f"What is the new requirement in {delta.section}?"
                answer = delta.new_text or "See the handout"
            elif delta.change_type == "modified":
                question = f"What changed in {delta.section}?"
                answer = delta.new_text or "See the handout"
            elif delta.change_type == "removed":
                question = f"What was removed from {delta.section}?"
                answer = delta.old_text or "See the handout"
            else:
                continue

            questions.append({
                "question": question,
                "answer": answer,
                "type": "short_answer",
            })

        # Add a general question
        questions.append({
            "question": f"How many changes were made in Revision {deltas[0].section if deltas else 'N/A'}?",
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

        Returns a dict mapping role name to TrainingPacket.
        """
        if not old_sop_text.strip():
            raise ValueError("old_sop_text must not be empty")
        if not new_sop_text.strip():
            raise ValueError("new_sop_text must not be empty")

        if roles is None:
            roles = list(self._generator.ROLES.keys())

        packets: dict[str, TrainingPacket] = {}

        for role in roles:
            packet = self._generator.generate_packet(
                role=role,
                old_sop_text=old_sop_text,
                new_sop_text=new_sop_text,
                revision_number=revision_number,
                diagram_url=diagram_url,
            )
            packets[role] = packet

        return packets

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
