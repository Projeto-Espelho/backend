from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.schemas.activity import ActivityCompetencySummary, ActivityResponse


class RecommendationItemResponse(BaseModel):
    id: UUID
    priority: int
    recommendation_score: float | None
    reason: str | None
    competency: ActivityCompetencySummary
    activity: ActivityResponse


class RecommendationRunResponse(BaseModel):
    id: UUID
    assessment_result_id: UUID
    algorithm_version: str
    generated_at: datetime
    items: list[RecommendationItemResponse]
