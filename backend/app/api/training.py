from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.app.services.sop_training_packet import (
    SOPTrainingPacketService,
)


router = APIRouter(
    prefix="/training-packet",
    tags=["training"],
)


class TrainingPacketRequest(BaseModel):
    old_sop_text: str = Field(
        ..., min_length=1, description="The superseded SOP text"
    )
    new_sop_text: str = Field(
        ..., min_length=1, description="The current SOP text"
    )
    revision_number: str | None = Field(
        default=None,
        description="Revision number (extracted from text if omitted)",
    )
    diagram_url: str | None = Field(
        default=None, description="URL of the procedure diagram"
    )
    roles: list[str] | None = Field(
        default=None,
        description="Roles to generate packets for (default: operator + supervisor)",
    )


class QuizQuestion(BaseModel):
    question: str
    answer: str
    type: str


class RolePacketResponse(BaseModel):
    role: str
    revision_number: str
    handout_content: str
    quiz_questions: list[QuizQuestion]
    attestation_content: str
    diagram_url: str | None = None


class TrainingPacketResponse(BaseModel):
    packets: list[RolePacketResponse]
    delta_count: int
    revision_number: str


@router.post(
    "",
    response_model=TrainingPacketResponse,
    status_code=status.HTTP_200_OK,
)
def generate_training_packet(
    payload: TrainingPacketRequest,
) -> TrainingPacketResponse:
    """
    Generate role-specific SOP training packets from a revision diff.

    Produces delta-only handouts, quizzes, and attestation forms for
    each requested role.  The SuperDocs export step is optional and
    requires SUPERDOCS_API_KEY to be set.
    """
    service = SOPTrainingPacketService()

    try:
        packets = service.generate_training_packet(
            old_sop_text=payload.old_sop_text,
            new_sop_text=payload.new_sop_text,
            revision_number=payload.revision_number,
            diagram_url=payload.diagram_url,
            roles=payload.roles,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # Count deltas from the first packet's handout to estimate change count.
    from backend.app.services.sop_training_packet import SOPRevisionAnalyzer

    analyzer = SOPRevisionAnalyzer()
    deltas = analyzer.extract_deltas(
        payload.old_sop_text, payload.new_sop_text
    )

    # Use any packet's revision number for the top-level response.
    first_packet = next(iter(packets.values()))

    role_responses = [
        RolePacketResponse(
            role=role,
            revision_number=packet.revision_number,
            handout_content=packet.handout_content,
            quiz_questions=[
                QuizQuestion(**q) for q in packet.quiz_questions
            ],
            attestation_content=packet.attestation_content,
            diagram_url=packet.diagram_url,
        )
        for role, packet in packets.items()
    ]

    return TrainingPacketResponse(
        packets=role_responses,
        delta_count=len(deltas),
        revision_number=first_packet.revision_number,
    )
