from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

class PathActivity(BaseModel):
    item_id: UUID
    activity_id: UUID
    code: str
    version: int
    title: str
    level: int
    position: int
    estimated_minutes: int | None
    activity_type: str
    required: bool
    available: bool
    state: Literal["locked", "available", "in_progress", "completed", "unavailable"]
    first_completed_at: datetime | None
    active_attempt_id: UUID | None

class PathProgress(BaseModel):
    id: UUID
    code: str
    name: str
    description: str
    objective: str
    competency_id: UUID
    position: int
    is_active: bool
    journey_id: UUID | None
    reference_result_id: UUID | None
    reference_score: float | None
    entry_level: int | None
    entry_position: int | None
    state: Literal["not_started", "in_progress", "completed"]
    assessment_required: bool
    journey_progress: float
    catalog_coverage: float
    started_at: datetime | None
    last_interaction_at: datetime | None
    completed_at: datetime | None
    next_activity_id: UUID | None
    activities: list[PathActivity]

class LearningSuggestion(BaseModel):
    path_id: UUID
    competency_id: UUID
    reference_result_id: UUID
    activity_id: UUID
    attempt_id: UUID | None
    title: str
    level: int
    priority: int
    kind: Literal["start", "resume", "continue"]
    reason: str

class LearningRecommendations(BaseModel):
    algorithm_version: Literal["learning-v1"] = "learning-v1"
    state: Literal["assessment_required", "available", "completed", "catalog_unavailable"]
    items: list[LearningSuggestion]
    review_available: bool
