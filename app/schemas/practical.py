from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field, model_validator
from app.schemas.learning import StrictInput
from app.schemas.activity_content import Identifier, Text

class PracticalOption(StrictInput):
    id: Identifier
    text: Text

class PracticalQuestion(StrictInput):
    id: Identifier
    skill: Text
    scenario: Text
    options: list[PracticalOption] = Field(min_length=3, max_length=3)
    reference_option_id: Identifier
    rationale: Text

    @model_validator(mode="after")
    def references(self):
        ids = {o.id for o in self.options}
        if len(ids) != 3 or self.reference_option_id not in ids:
            raise ValueError("Invalid practical answer references")
        return self

class PracticalDefinition(StrictInput):
    questions: list[PracticalQuestion] = Field(min_length=4, max_length=4)
    interpretation: Text

    @model_validator(mode="after")
    def identifiers(self):
        if len({q.id for q in self.questions}) != len(self.questions):
            raise ValueError("Duplicate practical question")
        return self

class PracticalStart(StrictInput):
    phase: Literal["initial", "final"]

class PracticalAnswers(StrictInput):
    answers: dict[Identifier, Identifier] = Field(min_length=1, max_length=4)

class PublicPracticalQuestion(BaseModel):
    id: str
    skill: str
    scenario: str
    options: list[PracticalOption]

class PracticalResult(BaseModel):
    points: int
    maximum_points: int
    score: float
    baseline_valid: bool
    completed_at: datetime

class PracticalSessionResponse(BaseModel):
    id: UUID
    journey_id: UUID
    form_id: UUID
    competency_id: UUID
    phase: Literal["initial", "final"]
    version: int
    status: Literal["in_progress", "completed"]
    questions: list[PublicPracticalQuestion]
    answers: dict[str, str]
    result: PracticalResult | None
    interpretation: str
    # Reference answers are exposed only after this journey's post-test is complete.
    feedback: list[dict[str, str]] | None

class PracticalAvailability(BaseModel):
    path_id: UUID
    journey_id: UUID | None
    initial_available: bool
    final_available: bool
    initial_session_id: UUID | None
    final_session_id: UUID | None
    reason: str

class PracticalEvolution(BaseModel):
    path_id: UUID
    journey_id: UUID | None
    initial_score: float | None
    final_score: float | None
    evolution_pp: float | None
    measured: bool
    reason: str
