from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.activity_content import ExecutionState
from app.schemas.activity import ActivityCompetencySummary, ActivityResponse


class ActivityProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    progress_percent: int = Field(strict=True, ge=0, le=100)


class ActivityAttemptResponse(BaseModel):
    id: UUID
    activity_id: UUID
    recommendation_item_id: UUID | None
    competency: ActivityCompetencySummary | None
    execution_state: ExecutionState = Field(default_factory=ExecutionState)
    status: Literal["not_started", "in_progress", "completed", "abandoned"]
    progress_percent: int
    started_at: datetime | None
    completed_at: datetime | None
    last_accessed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    activity: ActivityResponse


class ProgressSummary(BaseModel):
    total_started: int
    total_completed: int
    completion_percentage: float


class CompetencyProgressResponse(ActivityCompetencySummary):
    completed_activities: int


class ActivityHistoryResponse(BaseModel):
    not_started: list[ActivityAttemptResponse]
    in_progress: list[ActivityAttemptResponse]
    completed: list[ActivityAttemptResponse]
    abandoned: list[ActivityAttemptResponse]
    summary: ProgressSummary
    competencies: list[CompetencyProgressResponse]


class StepSubmissionResponse(BaseModel):
    attempt: ActivityAttemptResponse
    step_id: str
    feedback: list[str]
