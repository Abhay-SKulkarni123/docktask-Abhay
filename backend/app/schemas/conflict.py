from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ConflictResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    title: str
    description: str
    severity: str
    status: str
    evidence_json: list[dict[str, Any]] | None = None
    created_at: datetime