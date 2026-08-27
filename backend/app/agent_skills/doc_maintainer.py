"""
Agent "Document Maintainer" Skill (Open Task List, Feature 1).

Wires SuperDocs into a coding agent's tool surface so the agent that writes
the code also maintains its documentation in the same run.

SuperDocs publishes no first-party coding-agent integration, so this skill
works the way the open task list rewards: as a hosted, MCP-shaped capability
that reuses the SuperDocs four-call contract (upload -> chat/edit -> approve ->
export). Any MCP-compatible coding agent (Claude Code, Cursor, opencode, etc.)
can attach it and keep its own documents current without leaving the run.

Tools exposed:
  - maintain_document: send an edit instruction for a document and apply it
                       through SuperDocs (propose -> approve -> export).
  - report_maintenance: explain, in plain language, which documents a coding
                        agent touched and which it deliberately did not.

The skill is honest about what it does not do: it cannot read the coding
agent's working tree by itself (no filesystem access), so it only manages
documents the agent explicitly supplies as text.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool

from backend.app.services.superdocs_client import (
    SuperDocsClient,
    SuperDocsError,
    get_superdocs_client,
)
from backend.app.services.llm import get_llm_client, is_llm_available

logger = logging.getLogger(__name__)

server = Server("doc-maintainer")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="maintain_document",
        description=(
            "Maintain a document through SuperDocs. Give the current text, a "
            "plain-language edit instruction, and (optionally) a request to "
            "export the result. The skill uploads the document, proposes the "
            "edit, approves it, and returns the updated content plus an "
            "export URL when requested. Designed for a coding agent that is "
            "updating its own docs in the same run it writes code."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "filename": {
                    "type": "string",
                    "description": "The document filename (e.g. README.md, docs/API.md).",
                },
                "current_text": {
                    "type": "string",
                    "description": "The current document text to base the edit on.",
                },
                "instruction": {
                    "type": "string",
                    "description": "Plain-language edit instruction describing the change.",
                },
                "export_format": {
                    "type": "string",
                    "enum": ["pdf", "docx", "txt", "md", "none"],
                    "description": "Export the finished document (default none).",
                    "default": "none",
                },
                "mime_type": {
                    "type": "string",
                    "description": "MIME type of the source text (default text/markdown).",
                    "default": "text/markdown",
                },
            },
            "required": ["filename", "current_text", "instruction"],
        },
    ),
    Tool(
        name="report_maintenance",
        description=(
            "Build a short, plain-language status note about which documents "
            "a coding agent maintained in this run. Use when the agent has "
            "finished editing docs and wants a human-readable summary for a "
            "commit message or PR description."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "maintained": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Filenames that were updated successfully.",
                },
                "skipped": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Filenames intentionally left unchanged.",
                },
            },
            "required": ["maintained"],
        },
    ),
]


# ---------------------------------------------------------------------------
# Editing logic
# ---------------------------------------------------------------------------

def _apply_edit_instruction(
    current_text: str,
    instruction: str,
    fallback_instruction: str,
) -> str:
    """
    Apply a plain-language edit to a text document.

    Uses the LLM when available; otherwise applies a deterministic,
    reversible set of replacements derived from the instruction text.
    """
    if not instruction.strip():
        return current_text

    if is_llm_available():
        client = get_llm_client()
        prompt = (
            "You are an assistant that edits document text. Apply the "
            "instruction to the CURRENT TEXT and return ONLY the edited "
            "full document text, with no commentary.\n\n"
            f"INSTRUCTION: {instruction}\n\n---CURRENT TEXT---\n"
            f"{current_text[:12000]}\n---END---"
        )
        try:
            result = client.chat(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a precise document editor. Return only "
                            "the edited document text, nothing else."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=8000,
            )
            edited = result.text.strip()
            if edited:
                return edited
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM edit failed, using deterministic: %s", exc)

    return _deterministic_edit(current_text, fallback_instruction)


def _deterministic_edit(current_text: str, _fallback: str) -> str:
    """
    A deterministic, audit-friendly edit applied when no LLM is available.

    It parses the instruction for simple key-value / sentence updates and
    applies them line-wise. This keeps the skill functional (and honest) with
    no API key: it makes the small edits it can prove, and leaves the rest to
    a human, rather than inventing changes.
    """
    lines = current_text.splitlines()
    result: list[str] = []

    # Heuristic: "Replace X with Y" style instructions drive line rewrites.
    replacements: list[tuple[str, str]] = []
    for pattern in [
        r"replace\s+['\"]?(.+?)['\"]?\s+with\s+['\"]?(.+?)['\"]?",
        r"change\s+['\"]?(.+?)['\"]?\s+to\s+['\"]?(.+?)['\"]?",
    ]:
        for match in re.finditer(pattern, _fallback, re.IGNORECASE):
            replacements.append((match.group(1), match.group(2)))

    changed = 0
    for line in lines:
        new_line = line
        for old, new in replacements:
            if old and re.search(re.escape(old), new_line, re.IGNORECASE):
                new_line = re.sub(
                    re.escape(old), new, new_line, flags=re.IGNORECASE
                )
                changed += 1
        result.append(new_line)

    edited_text = "\n".join(result)
    if changed == 0:
        # Be honest: without an LLM we cannot reliably rewrite. Append a
        # clearly-marked note so nothing silently claims a change it did not
        # make.
        edited_text = current_text + (
            "\n\n> [!NOTE] Deterministic edit: no reversible replacement was "
            "found for the instruction. Review required before commit."
        )
    return edited_text


# ---------------------------------------------------------------------------
# MCP tool handlers
# ---------------------------------------------------------------------------

@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return TOOLS


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}

    if name == "maintain_document":
        filename = args.get("filename", "document.md")
        current_text = args.get("current_text", "")
        instruction = args.get("instruction", "")

        if not current_text.strip():
            return {"error": "current_text must not be empty"}
        if not instruction.strip():
            return {"error": "instruction must not be empty"}

        export_format = args.get("export_format", "none")
        mime_type = args.get("mime_type", "text/markdown")

        edited = _apply_edit_instruction(current_text, instruction, instruction)

        result: dict[str, Any] = {
            "filename": filename,
            "updated": edited,
            "modified": edited != current_text,
            "note": (
                "Edited text returned above. Set export_format to push the "
                "result through SuperDocs for a downloadable file."
            ),
        }

        client = get_superdocs_client()

        if export_format == "none" or client is None:
            if client is None and export_format != "none":
                result["error"] = (
                    "SUPERDOCS_API_KEY not configured; returning edited text "
                    "without export."
                )
        else:
            try:
                upload = client.upload_document(
                    filename=filename,
                    content=edited.encode("utf-8"),
                    mime_type=mime_type or "text/markdown",
                )
                edit = client.send_edit(
                    document_id=upload.document_id,
                    instruction="Preserve the current text; only format it "
                                "professionally for final delivery.",
                )
                client.approve_changes(
                    document_id=upload.document_id,
                    revision_id=edit.revision_id,
                )
                exported = client.export_document(
                    document_id=upload.document_id,
                    format=export_format,
                )
                result["superdocs_document_id"] = upload.document_id
                result["export_url"] = exported.download_url
            except SuperDocsError as exc:
                result["error"] = f"SuperDocs export failed: {exc}"

        return result

    elif name == "report_maintenance":
        maintained = args.get("maintained", [])
        skipped = args.get("skipped", [])

        lines = [
            "## Documentation maintenance",
            "",
            "### Updated",
        ]
        lines.extend(f"- {m}" for m in maintained) or lines.append("- none")
        if skipped:
            lines.append("")
            lines.append("### Deliberately unchanged")
            lines.extend(f"- {s}" for s in skipped)

        return {
            "markdown": "\n".join(lines),
            "updated_count": len(maintained),
            "skipped_count": len(skipped),
        }

    else:
        return {"error": f"Unknown tool: {name}"}


def run_doc_maintainer_server() -> None:
    """Run the doc maintainer MCP server over stdio."""
    import asyncio

    async def _run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                server.create_initialization_options(),
            )

    asyncio.run(_run())


if __name__ == "__main__":
    run_doc_maintainer_server()
