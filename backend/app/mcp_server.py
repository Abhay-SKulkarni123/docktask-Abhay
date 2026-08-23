"""
MCP (Model Context Protocol) server for SuperDocs.

Exposes the document intelligence system as an MCP server so that any
MCP-compatible client (Claude Code, Cursor, etc.) can drive the entire
workflow programmatically.

Tools exposed:
  - create_run: Create a new processing run
  - upload_document: Upload a document to a run
  - process_run: Process a run (extract, analyze, generate deliverable)
  - approve_run: Approve a run's review
  - reject_run: Reject a run's review
  - list_findings: List findings for a run
  - resolve_finding: Resolve a finding
  - generate_deliverable: Generate a grounded deliverable
  - get_deliverable: Get the deliverable for a run
  - search_documents: Semantic search across a run's documents
  - get_run: Get run status
  - list_rules: List rules for a run
  - create_rule: Create a rule for a run
  - evaluate_rules: Evaluate rules for a run
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool
from pydantic import BaseModel

from backend.app.db.session import SessionLocal
from backend.app.services.run_service import create_run, get_run, list_runs
from backend.app.services.document_service import create_document, get_document
from backend.app.services.orchestrator import (
    OrchestrationError,
    approve_run,
    process_run,
    reject_run,
)
from backend.app.services.finding_service import list_findings, resolve_finding
from backend.app.services.deliverable_service import (
    generate_deliverable,
    get_deliverable,
)
from backend.app.services.vector_store import VectorStore
from backend.app.services.rule_service import create_rule, list_rules
from backend.app.services.rule_evaluation import evaluate_run_rules
from backend.app.models.finding import Finding

logger = logging.getLogger(__name__)

server = Server("superdocs")


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        name="create_run",
        description="Create a new document processing run",
        inputSchema={
            "type": "object",
            "properties": {},
        },
    ),
    Tool(
        name="upload_document",
        description="Upload a document to a run. Provide run_id, filename, content (base64), and mime_type.",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
                "filename": {"type": "string", "description": "The document filename"},
                "content": {"type": "string", "description": "Base64-encoded file content"},
                "mime_type": {"type": "string", "description": "MIME type (e.g. text/plain, application/pdf)"},
            },
            "required": ["run_id", "filename", "content", "mime_type"],
        },
    ),
    Tool(
        name="process_run",
        description="Process a run: extract text, analyze, generate evidence and deliverable",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID to process"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="approve_run",
        description="Approve a run's review (human gate)",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID to approve"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="reject_run",
        description="Reject a run's review (human gate)",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID to reject"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="list_findings",
        description="List all findings for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="resolve_finding",
        description="Resolve a finding by ID",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
                "finding_id": {"type": "string", "description": "The finding ID to resolve"},
            },
            "required": ["run_id", "finding_id"],
        },
    ),
    Tool(
        name="generate_deliverable",
        description="Generate a grounded deliverable for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
                "title": {"type": "string", "description": "Optional title for the deliverable"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="get_deliverable",
        description="Get the deliverable for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="search_documents",
        description="Semantic search across a run's documents",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
                "query": {"type": "string", "description": "Search query"},
                "limit": {"type": "integer", "description": "Max results (default 5)", "default": 5},
            },
            "required": ["run_id", "query"],
        },
    ),
    Tool(
        name="get_run",
        description="Get the status of a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="list_rules",
        description="List all rules for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
        },
    ),
    Tool(
        name="create_rule",
        description="Create a rule for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
                "name": {"type": "string", "description": "Rule name"},
                "description": {"type": "string", "description": "Rule description (optional)"},
                "requirement": {"type": "string", "description": "The requirement text"},
                "severity": {"type": "string", "description": "Severity level (default: medium)"},
            },
            "required": ["run_id", "name", "requirement"],
        },
    ),
    Tool(
        name="evaluate_rules",
        description="Evaluate all rules for a run",
        inputSchema={
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "The run ID"},
            },
            "required": ["run_id"],
        },
    ),
]


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------

def _serialize_run(run: Any) -> dict[str, Any]:
    """Convert a Run model to a JSON-serializable dict."""
    return {
        "id": str(run.id),
        "status": run.status.value if hasattr(run.status, "value") else str(run.status),
        "current_stage": run.current_stage.value if hasattr(run.current_stage, "value") else str(run.current_stage),
        "review_status": run.review_status.value if hasattr(run.review_status, "value") else str(run.review_status),
        "error_message": run.error_message,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "updated_at": run.updated_at.isoformat() if run.updated_at else None,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "model_name": run.model_name,
        "input_tokens": run.input_tokens,
        "output_tokens": run.output_tokens,
        "estimated_cost": run.estimated_cost,
        "total_duration_ms": run.total_duration_ms,
        "stage_timings": run.stage_timings_json,
    }


def _serialize_finding(finding: Any) -> dict[str, Any]:
    """Convert a Finding model to a JSON-serializable dict."""
    return {
        "id": str(finding.id),
        "run_id": str(finding.run_id),
        "type": finding.type.value if hasattr(finding.type, "value") else str(finding.type),
        "title": finding.title,
        "description": finding.description,
        "severity": finding.severity,
        "status": finding.status.value if hasattr(finding.status, "value") else str(finding.status),
        "source_type": finding.source_type,
        "source_id": str(finding.source_id),
        "created_at": finding.created_at.isoformat() if finding.created_at else None,
        "resolved_at": finding.resolved_at.isoformat() if finding.resolved_at else None,
    }


def _serialize_deliverable(deliverable: Any) -> dict[str, Any]:
    """Convert a Deliverable model to a JSON-serializable dict."""
    return {
        "id": str(deliverable.id),
        "run_id": str(deliverable.run_id),
        "title": deliverable.title,
        "content": deliverable.content,
        "evidence_links": deliverable.evidence_links,
        "conflicts": deliverable.conflicts,
        "status": deliverable.status,
        "created_at": deliverable.created_at.isoformat() if deliverable.created_at else None,
        "updated_at": deliverable.updated_at.isoformat() if deliverable.updated_at else None,
    }


@server.list_tools()
async def handle_list_tools() -> list[Tool]:
    return TOOLS


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments or {}

    with SessionLocal() as db:
        if name == "create_run":
            run = create_run(db)
            return {"result": _serialize_run(run)}

        elif name == "upload_document":
            run_id = uuid.UUID(args["run_id"])
            run = get_run(db, run_id)
            if run is None:
                return {"error": f"Run {run_id} not found"}

            import base64

            content = base64.b64decode(args["content"])

            document = create_document(
                db=db,
                run=run,
                filename=args["filename"],
                mime_type=args["mime_type"],
                content=content,
            )
            return {"result": {"id": str(document.id), "filename": document.filename}}

        elif name == "process_run":
            run_id = uuid.UUID(args["run_id"])
            try:
                run = process_run(db, run_id)
                return {"result": _serialize_run(run)}
            except OrchestrationError as exc:
                return {"error": str(exc)}

        elif name == "approve_run":
            run_id = uuid.UUID(args["run_id"])
            try:
                run = approve_run(db, run_id)
                return {"result": _serialize_run(run)}
            except OrchestrationError as exc:
                return {"error": str(exc)}

        elif name == "reject_run":
            run_id = uuid.UUID(args["run_id"])
            try:
                run = reject_run(db, run_id)
                return {"result": _serialize_run(run)}
            except OrchestrationError as exc:
                return {"error": str(exc)}

        elif name == "list_findings":
            run_id = uuid.UUID(args["run_id"])
            findings = list_findings(db, run_id)
            return {"result": [_serialize_finding(f) for f in findings]}

        elif name == "resolve_finding":
            run_id = uuid.UUID(args["run_id"])
            finding_id = uuid.UUID(args["finding_id"])
            finding = db.get(Finding, finding_id)
            if finding is None or finding.run_id != run_id:
                return {"error": "Finding not found"}
            result = resolve_finding(db, finding)
            return {"result": _serialize_finding(result)}

        elif name == "generate_deliverable":
            run_id = uuid.UUID(args["run_id"])
            title = args.get("title")
            try:
                deliverable = generate_deliverable(db, run_id, title)
                return {"result": _serialize_deliverable(deliverable)}
            except ValueError as exc:
                return {"error": str(exc)}

        elif name == "get_deliverable":
            run_id = uuid.UUID(args["run_id"])
            deliverable = get_deliverable(db, run_id)
            if deliverable is None:
                return {"error": "No deliverable found for this run"}
            return {"result": _serialize_deliverable(deliverable)}

        elif name == "search_documents":
            run_id = uuid.UUID(args["run_id"])
            query = args["query"]
            limit = args.get("limit", 5)
            vector_store = VectorStore(db)
            results = vector_store.similarity_search(
                query=query,
                run_id=run_id,
                limit=limit,
            )
            hits = []
            for doc, score in results:
                excerpt = doc.extracted_text or doc.summary or ""
                if len(excerpt) > 200:
                    excerpt = excerpt[:200] + "..."
                hits.append({
                    "document_id": str(doc.id),
                    "filename": doc.filename,
                    "similarity": round(score, 4),
                    "excerpt": excerpt,
                })
            return {"result": hits}

        elif name == "get_run":
            run_id = uuid.UUID(args["run_id"])
            run = get_run(db, run_id)
            if run is None:
                return {"error": f"Run {run_id} not found"}
            return {"result": _serialize_run(run)}

        elif name == "list_rules":
            run_id = uuid.UUID(args["run_id"])
            rules = list_rules(db, run_id)
            return {"result": [
                {
                    "id": str(r.id),
                    "name": r.name,
                    "description": r.description,
                    "requirement": r.requirement,
                    "severity": r.severity,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rules
            ]}

        elif name == "create_rule":
            run_id = uuid.UUID(args["run_id"])
            rule = create_rule(
                db,
                run_id,
                name=args["name"],
                description=args.get("description"),
                requirement=args["requirement"],
                severity=args.get("severity", "medium"),
            )
            return {"result": {"id": str(rule.id), "name": rule.name}}

        elif name == "evaluate_rules":
            run_id = uuid.UUID(args["run_id"])
            evaluations = evaluate_run_rules(db, run_id)
            return {"result": evaluations}

        else:
            return {"error": f"Unknown tool: {name}"}


def run_mcp_server() -> None:
    """Run the MCP server over stdio."""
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
    run_mcp_server()
