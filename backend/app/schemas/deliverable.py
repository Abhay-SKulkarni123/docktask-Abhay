import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class DeliverableResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    title: str
    content: str
    evidence_links: list[dict[str, Any]] | None
    conflicts: list[dict[str, Any]] | None
    status: str
    created_at: datetime
    updated_at: datetime
