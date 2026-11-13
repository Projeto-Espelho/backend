from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.activity_content import ActivityContent


class ActivityCompetencySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


class ActivityCompetencyResponse(BaseModel):
    competency: ActivityCompetencySummary
    weight: float


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str | None = None
    version: int | None = None
    level: int | None = None
    content: ActivityContent | None = None
    title: str
    description: str
    instructions: str | None
    difficulty: str | None
    estimated_minutes: int | None
    activity_type: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    competencies: list[ActivityCompetencyResponse]
