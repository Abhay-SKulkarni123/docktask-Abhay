from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class FindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    type: str
    title: str
    description: str
    severity: str
    status: str
    source_type: str
    source_id: UUID
    evidence_json: list[dict[str, Any]] | None = None
    created_at: datetime
    resolved_at: datetime | None
