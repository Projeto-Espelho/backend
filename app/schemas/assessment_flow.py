from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssessmentOptionResponse(BaseModel):
    id: UUID
    text: str
    sort_order: int


class AssessmentQuestionResponse(BaseModel):
    id: UUID
    code: str
    text: str
    sort_order: int
    is_required: bool
    options: list[AssessmentOptionResponse]


class ActiveAssessmentResponse(BaseModel):
    id: UUID
    instrument_id: UUID
    title: str
    version: int
    questions: list[AssessmentQuestionResponse]


class AssessmentSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assessment_version_id: UUID
    status: str
    started_at: datetime
    completed_at: datetime | None


class AssessmentAnswerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: UUID
    option_id: UUID


class AssessmentResponsesCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    responses: list[AssessmentAnswerCreate] = Field(min_length=1)


class AssessmentResponsesResponse(BaseModel):
    session_id: UUID
    responses: list[AssessmentAnswerCreate]


class AssessmentScoreResponse(BaseModel):
    competency_id: UUID
    code: str
    name: str
    raw_score: float
    normalized_score: float
    level: str
    level_number: int


class AssessmentTraitScoreResponse(BaseModel):
    trait_id: UUID
    code: str
    name: str
    raw_score: float
    normalized_score: float
    centered_score: float


class AssessmentResultResponse(BaseModel):
    id: UUID
    assessment_id: UUID
    completed_at: datetime
    scoring_version: str
    focus_competency_id: UUID
    scores: list[AssessmentScoreResponse]
    trait_scores: list[AssessmentTraitScoreResponse] = Field(default_factory=list)


class AssessmentSessionDetail(AssessmentSessionResponse):
    assessment: ActiveAssessmentResponse
    responses: list[AssessmentAnswerCreate]
