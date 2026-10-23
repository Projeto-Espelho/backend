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


class AssessmentVersionCreate(BaseModel):
    instrument_id: UUID
    version: int
    title: str | None = None
    description: str | None = None


class AssessmentVersionResponse(BaseModel):
    id: UUID
    instrument_id: UUID
    version: int
    title: str | None
    description: str | None
    status: str
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class QuestionCreate(BaseModel):
    assessment_version_id: UUID
    code: str
    text: str
    sort_order: int
    is_required: bool = True


class QuestionResponse(BaseModel):
    id: UUID
    assessment_version_id: UUID
    code: str
    text: str
    sort_order: int
    is_required: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
