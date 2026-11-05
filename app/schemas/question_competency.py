from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QuestionCompetencyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: UUID
    competency_id: UUID
    weight: Decimal = Field(default=Decimal("1"), gt=0, max_digits=10, decimal_places=4)
    reverse_scored: bool = False


class QuestionCompetencyResponse(QuestionCompetencyCreate):
    model_config = ConfigDict(from_attributes=True)
