"""
Tests for Report Writer MCP Skill (Task 2, Build 2).

Covers:
  1. structure_report — deterministic fallback, input validation
  2. _deterministic_structure — heading/summary/findings extraction
  3. render_report — Markdown rendering
  4. render_report_with_template — template rendering, missing placeholders
  5. MCP tool handlers — write_report, write_report_with_template, unknown tool
  6. API endpoint — POST /report, POST /report/template
"""

from __future__ import annotations

import asyncio
import io
import json
import uuid

from fastapi.testclient import TestClient


SAMPLE_RESEARCH = """\
# Market Analysis: Q4 2026

## Summary
The enterprise document intelligence market is growing at 15% CAGR.
Key drivers include regulatory compliance and audit readiness.

## Key Findings
- Document review automation saves 60% of analyst time
- Regulatory compliance is the top buyer motivation
- Cloud-based solutions dominate new deployments
- AI-powered extraction reduces manual data entry by 80%

## Competitive Landscape
Major players include DocuSign, Ironclad, and emerging startups.
The market is fragmented with no single dominant platform.
Pricing ranges from $10/user/month to enterprise custom quotes.
"""


def _client() -> TestClient:
    from backend.app.main import app
    return TestClient(app)


# =========================================================================
# 1. structure_report
# =========================================================================

def test_structure_report_deterministic() -> None:
    """Without an API key, structure_report uses deterministic heuristics."""
    from backend.app.agent_skills.report_writer import structure_report

    result = structure_report(SAMPLE_RESEARCH)

    assert "title" in result
    assert "summary" in result
    assert "findings" in result
    assert "headings" in result
    assert "raw_research" in result
    assert result["raw_research"] == SAMPLE_RESEARCH


def test_structure_report_custom_title() -> None:
    """Passing a title overrides auto-detection."""
    from backend.app.agent_skills.report_writer import structure_report

    result = structure_report(SAMPLE_RESEARCH, title="My Report")

    assert result["title"] == "My Report"


def test_structure_report_empty_raises() -> None:
    """Empty research text must raise ValueError."""
    from backend.app.agent_skills.report_writer import structure_report

    try:
        structure_report("")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "research_text" in str(e)


def test_structure_report_whitespace_only_raises() -> None:
    """Whitespace-only research text must raise ValueError."""
    from backend.app.agent_skills.report_writer import structure_report

    try:
        structure_report("   \n\t  ")
        assert False, "Should have raised ValueError"
    except ValueError:
        pass


def test_deterministic_structure_extracts_headings() -> None:
    """Lines starting with # should be extracted as headings."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert len(result["headings"]) >= 3
    assert any("Market Analysis" in h for h in result["headings"])


def test_deterministic_structure_extracts_findings() -> None:
    """Bullet points should be extracted as findings."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert len(result["findings"]) >= 4
    assert any("60%" in f for f in result["findings"])


def test_deterministic_structure_summary() -> None:
    """Summary should be extracted from the first non-heading lines."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert result["summary"]
    assert len(result["summary"]) > 20


def test_deterministic_structure_no_headings() -> None:
    """Text without headings should get default headings."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    text = "Just plain text without any markdown structure.\nMore content here."
    result = _deterministic_structure(text)

    assert len(result["headings"]) >= 1
    assert "Research Report" in result["headings"][0]


def test_deterministic_structure_findings_from_paragraphs() -> None:
    """When no bullet points, paragraphs become findings."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    text = (
        "First finding is a long enough paragraph with more than twenty chars.\n\n"
        "Second finding is another long enough paragraph with details.\n\n"
        "Third."
    )
    result = _deterministic_structure(text)

    # Third paragraph is too short (< 20 chars), should not be a finding.
    assert len(result["findings"]) >= 2


# =========================================================================
# 2. render_report
# =========================================================================

def test_render_report_markdown() -> None:
    """render_report should produce valid Markdown with all sections."""
    from backend.app.agent_skills.report_writer import render_report

    structured = {
        "title": "Test Report",
        "summary": "This is a summary.",
        "findings": ["Finding one", "Finding two"],
        "raw_research": "Raw content here.",
    }

    md = render_report(structured)

    assert "# Test Report" in md
    assert "## Executive Summary" in md
    assert "This is a summary." in md
    assert "## Key Findings" in md
    assert "- Finding one" in md
    assert "- Finding two" in md
    assert "## Detailed Analysis" in md
    assert "Raw content here." in md


def test_render_report_empty_findings() -> None:
    """Empty findings list should not crash."""
    from backend.app.agent_skills.report_writer import render_report

    structured = {
        "title": "Report",
        "summary": "Summary.",
        "findings": [],
        "raw_research": "Content.",
    }

    md = render_report(structured)

    assert "# Report" in md
    assert "## Key Findings" in md


def test_deterministic_structure_title_from_heading() -> None:
    """The title should come from the top-level heading, not a body line."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert result["title"] == "Market Analysis: Q4 2026"


def test_deterministic_structure_findings_strip_markers() -> None:
    """Findings should not carry leading bullet markers (renderer re-adds them)."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert result["findings"]
    assert all(not f.startswith("-") for f in result["findings"])
    assert any("60%" in f for f in result["findings"])


def test_deterministic_structure_summary_excludes_bullets() -> None:
    """The summary should be leading prose, not bullet findings."""
    from backend.app.agent_skills.report_writer import _deterministic_structure

    result = _deterministic_structure(SAMPLE_RESEARCH)

    assert "60%" not in result["summary"]
    assert "15% CAGR" in result["summary"]


def test_render_report_single_coherent_document() -> None:
    """The rendered report must not replay the raw research verbatim, which
    would make the report appear to be generated twice."""
    from backend.app.agent_skills.report_writer import (
        render_report,
        structure_report,
    )

    md = render_report(structure_report(SAMPLE_RESEARCH))

    # Title appears once (as the H1).
    assert md.count("# Market Analysis: Q4 2026") == 1
    # Findings are single-bulleted, not double-dash.
    assert "- - " not in md
    # Executive summary is present and not duplicated back-to-back.
    assert md.count("## Executive Summary") == 1
    # Detailed Analysis keeps the non-duplicate source section only.
    assert "## Detailed Analysis" in md
    assert "### Competitive Landscape" in md


# =========================================================================
# 3. render_report_with_template
# =========================================================================

def test_render_report_with_template() -> None:
    """Template placeholders should be replaced with structured data."""
    from backend.app.agent_skills.report_writer import render_report_with_template

    structured = {
        "title": "My Report",
        "summary": "Summary text.",
        "findings": ["Finding A"],
        "raw_research": "Research body.",
    }
    template = "# {{title}}\n\n{{summary}}\n\n{{findings}}"

    result = render_report_with_template(structured, template)

    assert "# My Report" in result
    assert "Summary text." in result
    assert "- Finding A" in result


def test_render_report_with_template_missing_placeholders() -> None:
    """Template with no placeholders should be returned as-is."""
    from backend.app.agent_skills.report_writer import render_report_with_template

    structured = {
        "title": "Report",
        "summary": "Summary.",
        "findings": [],
        "raw_research": "Content.",
    }
    template = "Static template with no placeholders."

    result = render_report_with_template(structured, template)

    assert result == "Static template with no placeholders."


def test_render_report_with_template_partial_placeholders() -> None:
    """Template with only some placeholders should only replace those."""
    from backend.app.agent_skills.report_writer import render_report_with_template

    structured = {
        "title": "Report",
        "summary": "Summary.",
        "findings": [],
        "raw_research": "Content.",
    }
    template = "# {{title}}\n\nStatic content."

    result = render_report_with_template(structured, template)

    assert "# Report" in result
    assert "Static content." in result


# =========================================================================
# 4. MCP tool handlers
# =========================================================================

def test_mcp_write_report() -> None:
    """The write_report MCP tool must return structured output."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {
        "research_text": SAMPLE_RESEARCH,
    }))

    assert "title" in result
    assert "summary" in result
    assert "findings" in result
    assert "report" in result
    assert len(result["findings"]) >= 1


def test_mcp_write_report_with_title() -> None:
    """The write_report tool should accept an optional title."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {
        "research_text": SAMPLE_RESEARCH,
        "title": "Custom Title",
    }))

    assert result["title"] == "Custom Title"


def test_mcp_write_report_empty_text() -> None:
    """Empty research_text must return an error."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {
        "research_text": "",
    }))

    assert "error" in result
    assert "research_text" in result["error"]


def test_mcp_write_report_no_args() -> None:
    """Missing research_text must return an error."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {}))

    assert "error" in result


def test_mcp_write_report_with_template() -> None:
    """The write_report_with_template tool must use the template."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report_with_template", {
        "research_text": SAMPLE_RESEARCH,
        "template": "# {{title}}\n\n{{findings}}",
    }))

    assert "title" in result
    assert "report" in result
    assert "#" in result["report"]


def test_mcp_write_report_with_template_empty_text() -> None:
    """Empty research_text in template tool must return an error."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report_with_template", {
        "research_text": "",
        "template": "{{title}}",
    }))

    assert "error" in result


def test_mcp_write_report_with_template_empty_template() -> None:
    """Empty template must return an error."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report_with_template", {
        "research_text": SAMPLE_RESEARCH,
        "template": "",
    }))

    assert "error" in result


def test_mcp_unknown_tool() -> None:
    """Unknown tool names must return an error."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("nonexistent_tool", {}))

    assert "error" in result
    assert "Unknown tool" in result["error"]


def test_mcp_tools_list() -> None:
    """The MCP server must expose exactly 2 tools."""
    from backend.app.agent_skills.report_writer import TOOLS

    tool_names = {tool.name for tool in TOOLS}
    assert tool_names == {"write_report", "write_report_with_template"}
    assert len(TOOLS) == 2


# =========================================================================
# 5. SuperDocs export behavior
# =========================================================================

def test_mcp_write_report_no_superdocs_key() -> None:
    """write_report with use_superdocs=True but no key returns error in result."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {
        "research_text": SAMPLE_RESEARCH,
        "use_superdocs": True,
        "export_format": "pdf",
    }))

    # Should still return the report content.
    assert "report" in result
    # Should have an error about missing API key.
    assert "error" in result
    assert "API key" in result["error"]


def test_mcp_write_report_export_none_format() -> None:
    """write_report with export_format='none' should not attempt export."""
    import asyncio
    from backend.app.agent_skills.report_writer import handle_call_tool

    result = asyncio.run(handle_call_tool("write_report", {
        "research_text": SAMPLE_RESEARCH,
        "export_format": "none",
    }))

    assert "report" in result
    assert "error" not in result


# =========================================================================
# 6. API endpoint — POST /report
# =========================================================================

def test_report_endpoint_returns_200() -> None:
    """POST /report with valid payload returns 200."""
    client = _client()

    response = client.post(
        "/report",
        json={"research_text": SAMPLE_RESEARCH},
    )

    assert response.status_code == 200
    data = response.json()
    assert "title" in data
    assert "summary" in data
    assert "findings" in data
    assert "report" in data


def test_report_endpoint_custom_title() -> None:
    """POST /report with a title uses it."""
    client = _client()

    response = client.post(
        "/report",
        json={
            "research_text": SAMPLE_RESEARCH,
            "title": "Custom Title",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Custom Title"


def test_report_endpoint_empty_text_422() -> None:
    """Empty research_text returns 422 (Pydantic validation)."""
    client = _client()

    response = client.post(
        "/report",
        json={"research_text": ""},
    )

    assert response.status_code == 422


def test_report_endpoint_findings_not_empty() -> None:
    """Research with bullet points should produce findings."""
    client = _client()

    response = client.post(
        "/report",
        json={"research_text": SAMPLE_RESEARCH},
    )

    data = response.json()
    assert len(data["findings"]) >= 1


def test_report_endpoint_report_is_markdown() -> None:
    """The report field should contain Markdown."""
    client = _client()

    response = client.post(
        "/report",
        json={"research_text": SAMPLE_RESEARCH},
    )

    data = response.json()
    assert "# " in data["report"]
    assert "## " in data["report"]


def test_report_endpoint_single_coherent_report() -> None:
    """The API report should be a single coherent report with no duplicate
    title/sections and no double-bulleted findings."""
    client = _client()

    response = client.post(
        "/report",
        json={"research_text": SAMPLE_RESEARCH},
    )

    data = response.json()
    report = data["report"]
    # Correct title detected from the source heading.
    assert data["title"] == "Market Analysis: Q4 2026"
    # Findings are clean (no leading markers), and the report is not a replay.
    assert all(not f.startswith("-") for f in data["findings"])
    assert "- - " not in report
    assert report.count("# Market Analysis: Q4 2026") == 1


# =========================================================================
# 7. API endpoint — POST /report/template
# =========================================================================

def test_report_template_endpoint_returns_200() -> None:
    """POST /report/template with valid payload returns 200."""
    client = _client()

    response = client.post(
        "/report/template",
        json={
            "research_text": SAMPLE_RESEARCH,
            "template": "# {{title}}\n\n{{summary}}\n\n{{findings}}",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "title" in data
    assert "report" in data


def test_report_template_endpoint_uses_template() -> None:
    """The report should reflect the custom template structure."""
    client = _client()

    response = client.post(
        "/report/template",
        json={
            "research_text": SAMPLE_RESEARCH,
            "template": "CUSTOM_HEADER: {{title}}\n\nBODY: {{summary}}",
        },
    )

    data = response.json()
    assert "CUSTOM_HEADER:" in data["report"]
    assert "BODY:" in data["report"]


def test_report_template_endpoint_empty_text_422() -> None:
    """Empty research_text returns 422."""
    client = _client()

    response = client.post(
        "/report/template",
        json={
            "research_text": "",
            "template": "{{title}}",
        },
    )

    assert response.status_code == 422


def test_report_template_endpoint_empty_template_422() -> None:
    """Empty template returns 422."""
    client = _client()

    response = client.post(
        "/report/template",
        json={
            "research_text": SAMPLE_RESEARCH,
            "template": "",
        },
    )

    assert response.status_code == 422


def test_report_template_endpoint_report_contains_findings() -> None:
    """Report should contain formatted findings from the research."""
    client = _client()

    response = client.post(
        "/report/template",
        json={
            "research_text": SAMPLE_RESEARCH,
            "template": "{{findings}}",
        },
    )

    data = response.json()
    assert len(data["findings"]) >= 1
