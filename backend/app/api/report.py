from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.agent_skills.report_writer import (
    render_report,
    render_report_with_template,
    structure_report,
)


router = APIRouter(
    prefix="/report",
    tags=["report"],
)


class ReportRequest(BaseModel):
    research_text: str = Field(
        ..., min_length=1, description="Research content to structure"
    )
    title: str | None = Field(
        default=None, description="Optional report title"
    )


class ReportWithTemplateRequest(BaseModel):
    research_text: str = Field(
        ..., min_length=1, description="Research content to structure"
    )
    template: str = Field(
        ..., min_length=1, description="Template with placeholders"
    )
    title: str | None = Field(
        default=None, description="Optional report title"
    )


class ReportResponse(BaseModel):
    title: str
    summary: str
    findings: list[str]
    report: str


@router.post(
    "",
    response_model=ReportResponse,
    status_code=status.HTTP_200_OK,
)
def generate_report(
    payload: ReportRequest,
) -> ReportResponse:
    """
    Turn research text into a structured report with headings,
    summary, and findings. Uses deterministic heuristics when no
    LLM key is configured.
    """
    try:
        structured = structure_report(
            research_text=payload.research_text,
            title=payload.title,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    report_content = render_report(structured)

    return ReportResponse(
        title=structured["title"],
        summary=structured["summary"],
        findings=structured.get("findings", []),
        report=report_content,
    )


@router.post(
    "/template",
    response_model=ReportResponse,
    status_code=status.HTTP_200_OK,
)
def generate_report_with_template(
    payload: ReportWithTemplateRequest,
) -> ReportResponse:
    """
    Turn research text into a structured report using a custom template.
    The template may contain {{title}}, {{summary}}, {{findings}}, and
    {{raw_research}} placeholders.
    """
    try:
        structured = structure_report(
            research_text=payload.research_text,
            title=payload.title,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    report_content = render_report_with_template(structured, payload.template)

    return ReportResponse(
        title=structured["title"],
        summary=structured["summary"],
        findings=structured.get("findings", []),
        report=report_content,
    )
