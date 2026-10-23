from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AssessmentInstrumentCreate(BaseModel):
    name: str
    description: str | None = None


class AssessmentInstrumentResponse(BaseModel):
    id: UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
