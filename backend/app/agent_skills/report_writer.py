"""
Agent "Report Writer" Skill (Task 2, Build 2).

An MCP-based agent skill that takes whatever research an agent has
already produced in a conversation and turns it into a properly
structured report through SuperDocs.

The skill is packaged to the open Agent Skills spec (MCP), so it is
not tied to one coding-agent host. Any MCP-compatible agent (Claude
Code, Cursor, etc.) can use it.

Usage:
  1. The agent calls the "write_report" tool with the research text
  2. The skill structures it into headings, summary, and findings
  3. The skill uploads to SuperDocs, applies formatting, and exports

The skill itself is topic-agnostic: it supplies the report-writing
behavior, not any one industry's template.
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
from backend.app.services.llm import get_llm_client, is_llm_available, parse_json_response

logger = logging.getLogger(__name__)

server = Server("report-writer")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="write_report",
        description=(
            "Turn research text into a structured report. "
            "Takes messy, unformatted research and produces a "
            "properly headed, exportable report document with "
            "headings, a summary section, and findings. "
            "Optionally exports to SuperDocs as PDF."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "research_text": {
                    "type": "string",
                    "description": "The research content to structure into a report",
                },
                "title": {
                    "type": "string",
                    "description": "Optional report title (auto-generated if not provided)",
                },
                "export_format": {
                    "type": "string",
                    "enum": ["pdf", "docx", "txt", "none"],
                    "description": "Export format (default: none - just return the report)",
                    "default": "none",
                },
                "use_superdocs": {
                    "type": "boolean",
                    "description": "Whether to upload and export via SuperDocs API (default: false)",
                    "default": False,
                },
            },
            "required": ["research_text"],
        },
    ),
    Tool(
        name="write_report_with_template",
        description=(
            "Turn research text into a structured report using a "
            "custom template. The template should contain "
            "{{title}}, {{summary}}, {{findings}}, and {{raw_research}} "
            "placeholders."
        ),
        inputSchema={
            "type": "object",
            "properties": {
                "research_text": {
                    "type": "string",
                    "description": "The research content to structure",
                },
                "template": {
                    "type": "string",
                    "description": "Template with placeholders: {{title}}, {{summary}}, {{findings}}, {{raw_research}}",
                },
                "title": {
                    "type": "string",
                    "description": "Optional report title",
                },
            },
            "required": ["research_text", "template"],
        },
    ),
]


# ---------------------------------------------------------------------------
# Report generation logic
# ---------------------------------------------------------------------------

def _deterministic_structure(
    research_text: str,
    title: str | None = None,
) -> dict[str, Any]:
    """
    Structure research text into a report without an LLM.

    Uses heuristic parsing to identify headings, key points, and
    findings from the raw text.
    """
    lines = research_text.strip().split("\n")

    # Try to extract a title
    if title is None:
        title = "Research Report"
        for line in lines[:5]:
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                title = stripped
                break

    # Extract summary (first paragraph or first few lines)
    summary_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            summary_lines.append(stripped)
            if len(summary_lines) >= 3:
                break

    summary = " ".join(summary_lines) if summary_lines else "No summary available."

    # Extract findings (lines that look like bullet points or numbered items)
    findings: list[str] = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^[-*•]\s+", stripped) or re.match(r"^\d+\.\s+", stripped):
            findings.append(stripped)

    # If no findings found, use paragraphs as findings
    if not findings:
        paragraphs = [
            p.strip() for p in research_text.split("\n\n")
            if p.strip() and len(p.strip()) > 20
        ]
        findings = paragraphs[:10]

    # Extract headings (lines starting with #)
    headings: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            headings.append(stripped)

    # If no headings, create default structure
    if not headings:
        headings = ["# Research Report", "## Summary", "## Findings", "## Details"]

    return {
        "title": title,
        "summary": summary,
        "findings": findings,
        "headings": headings,
        "raw_research": research_text,
    }


def _llm_structure(
    research_text: str,
    title: str | None = None,
) -> dict[str, Any]:
    """
    Structure research text into a report using the LLM.

    The LLM is prompted to produce a structured report with headings,
    a summary, and findings.
    """
    client = get_llm_client()

    prompt = f"""
You are a report writing assistant. Take the following research text
and structure it into a professional report.

The report should have:
1. A clear title
2. An executive summary (2-3 sentences)
3. Key findings (as a list of bullet points)
4. Detailed sections with headings

Return your response as a JSON object with these fields:
- "title": The report title
- "summary": A 2-3 sentence executive summary
- "findings": A list of key findings (strings)
- "headings": A list of section headings
- "raw_research": The original research text

Research text:
---
{research_text[:8000]}
---
"""

    result = client.chat(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise report writing assistant. "
                    "Always return valid JSON. Never add commentary."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=4000,
        json_mode=True,
    )

    data = parse_json_response(result.text)
    if data is None:
        logger.warning("LLM returned invalid JSON, using deterministic fallback")
        return _deterministic_structure(research_text, title)

    # Ensure required fields
    data.setdefault("title", title or "Research Report")
    data.setdefault("summary", "No summary available.")
    data.setdefault("findings", [])
    data.setdefault("headings", ["# Report", "## Summary", "## Findings"])
    data.setdefault("raw_research", research_text)

    return data


def structure_report(
    research_text: str,
    title: str | None = None,
) -> dict[str, Any]:
    """
    Structure research text into a report.

    Uses the LLM when available; otherwise uses deterministic heuristics.
    """
    if not research_text or not research_text.strip():
        raise ValueError("research_text must not be empty")

    if is_llm_available():
        try:
            return _llm_structure(research_text, title)
        except Exception as exc:
            logger.warning("LLM structuring failed, using deterministic: %s", exc)
            return _deterministic_structure(research_text, title)

    return _deterministic_structure(research_text, title)


def render_report(structured: dict[str, Any]) -> str:
    """Render a structured report as Markdown."""
    lines: list[str] = []

    lines.append(f"# {structured['title']}")
    lines.append("")

    lines.append("## Executive Summary")
    lines.append("")
    lines.append(structured["summary"])
    lines.append("")

    lines.append("## Key Findings")
    lines.append("")
    for finding in structured.get("findings", []):
        lines.append(f"- {finding}")
    lines.append("")

    lines.append("## Detailed Analysis")
    lines.append("")
    lines.append(structured.get("raw_research", ""))
    lines.append("")

    return "\n".join(lines)


def render_report_with_template(
    structured: dict[str, Any],
    template: str,
) -> str:
    """Render a report using a custom template.

    Missing placeholders are replaced with empty strings instead of
    raising KeyError.
    """
    safe_values = {
        "title": structured.get("title", ""),
        "summary": structured.get("summary", ""),
        "findings": "\n".join(
            f"- {f}" for f in structured.get("findings", [])
        ),
        "raw_research": structured.get("raw_research", ""),
    }

    # Only replace placeholders that exist in the template.
    result = template
    for key, value in safe_values.items():
        placeholder = "{{" + key + "}}"
        if placeholder in result:
            result = result.replace(placeholder, value)

    return result


# ---------------------------------------------------------------------------
# MCP tool handlers
# ---------------------------------------------------------------------------

@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return TOOLS


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}

    if name == "write_report":
        research_text = args.get("research_text", "")
        if not research_text.strip():
            return {"error": "research_text must not be empty"}

        title = args.get("title")
        export_format = args.get("export_format", "none")
        use_superdocs = args.get("use_superdocs", False)

        # Structure the report
        structured = structure_report(research_text, title)
        report_content = render_report(structured)

        result: dict[str, Any] = {
            "title": structured["title"],
            "summary": structured["summary"],
            "findings": structured["findings"],
            "report": report_content,
        }

        # Export via SuperDocs if requested
        if use_superdocs and export_format != "none":
            client = get_superdocs_client()
            if client is None:
                result["error"] = (
                    "SuperDocs API key not configured. "
                    "Cannot export. Report content is returned above."
                )
            else:
                try:
                    upload_result = client.upload_document(
                        filename=f"{structured['title']}.md",
                        content=report_content.encode("utf-8"),
                        mime_type="text/markdown",
                    )

                    # Apply formatting instruction
                    client.send_edit(
                        document_id=upload_result.document_id,
                        instruction=(
                            "Format this as a professional report with "
                            "proper headings, a summary section, and "
                            "clear findings. Add page numbers."
                        ),
                    )

                    client.approve_changes(
                        document_id=upload_result.document_id,
                    )

                    export_result = client.export_document(
                        document_id=upload_result.document_id,
                        format=export_format,
                    )

                    result["superdocs_document_id"] = upload_result.document_id
                    result["export_url"] = export_result.download_url

                except SuperDocsError as exc:
                    result["error"] = f"SuperDocs export failed: {exc}"

        return result

    elif name == "write_report_with_template":
        research_text = args.get("research_text", "")
        if not research_text.strip():
            return {"error": "research_text must not be empty"}

        template = args.get("template", "")
        if not template.strip():
            return {"error": "template must not be empty"}

        title = args.get("title")

        structured = structure_report(research_text, title)
        report_content = render_report_with_template(structured, template)

        return {
            "title": structured["title"],
            "summary": structured["summary"],
            "findings": structured["findings"],
            "report": report_content,
        }

    else:
        return {"error": f"Unknown tool: {name}"}


def run_report_writer_server() -> None:
    """Run the report writer MCP server over stdio."""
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
    run_report_writer_server()
