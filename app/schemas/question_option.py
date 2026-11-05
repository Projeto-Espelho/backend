from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QuestionOptionCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    question_id: UUID
    label: str = Field(min_length=1, max_length=150)
    value: int = Field(strict=True, ge=-2147483648, le=2147483647)
    sort_order: int = Field(strict=True, gt=0, le=2147483647)


class QuestionOptionResponse(BaseModel):
    """The scoring value stays on the server, including in catalog reads."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question_id: UUID
    label: str
    sort_order: int
