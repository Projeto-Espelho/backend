from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CompetencyCreate(BaseModel):
    code: str
    name: str
    description: str | None = None


class CompetencyResponse(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)