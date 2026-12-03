from datetime import datetime
from uuid import UUID
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from app.schemas.learning import StrictInput
from app.schemas.practical import PracticalEvolution

class GoalCreate(StrictInput):
    request_key: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_-]+$')
    path_id: UUID | None = None
    title: str = Field(min_length=1,max_length=180)
    target: int = Field(strict=True,ge=1,le=100)
    starts_at: datetime
    ends_at: datetime
    timezone: str = Field(default='America/Sao_Paulo',max_length=80)

    @model_validator(mode='after')
    def dates(self):
        from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
        if self.starts_at.tzinfo is None or self.ends_at.tzinfo is None or self.ends_at<=self.starts_at:
            raise ValueError('Use timezone-aware dates and a positive period')
        if (self.ends_at-self.starts_at).days>366:raise ValueError('Goal period exceeds one year')
        try:ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError,ValueError):raise ValueError('Unknown IANA timezone')
        return self

class GoalPatch(StrictInput):
    title: str | None = Field(None,min_length=1,max_length=180)
    target: int | None = Field(None,strict=True,ge=1,le=100)
    deactivate: bool = Field(default=False,strict=True)

class GoalResponse(BaseModel):
    id: UUID
    path_id: UUID | None
    title: str
    target: int
    starts_at: datetime
    ends_at: datetime
    timezone: str
    count: int
    progress_percent: float
    state: Literal['scheduled','active','completed','expired','disabled']
    completed_at: datetime | None

class ReminderResponse(BaseModel):
    id: UUID
    kind: str
    message: str
    context: dict
    available_at: datetime
    read_at: datetime | None
    dismissed_at: datetime | None

class ReminderAction(StrictInput):
    action: Literal['read','dismiss']

class InteractionStart(StrictInput):
    attempt_id: UUID | None = None

class InteractionSignal(StrictInput):
    sequence: int = Field(strict=True,ge=1,le=1000000)
    active: bool = Field(strict=True)

class InteractionResponse(BaseModel):
    id: UUID
    attempt_id: UUID | None
    last_sequence: int
    last_signal_at: datetime | None
    active_seconds: int
    closed_at: datetime | None

class ExperienceInput(StrictInput):
    usefulness: int = Field(strict=True,ge=1,le=5)
    clarity: int = Field(strict=True,ge=1,le=5)
    satisfaction: int = Field(strict=True,ge=1,le=5)
    relevance: int = Field(strict=True,ge=1,le=5)
    comment: str | None = Field(None,max_length=2000)

class EventReceipt(BaseModel):
    id: UUID
    kind: str
    occurred_at: datetime

class AchievementResponse(BaseModel):
    id: UUID
    code: str
    title: str
    description: str
    earned_at: datetime | None
    presentation_enabled: bool

class EngagementMetrics(BaseModel):
    period_start: datetime
    period_end: datetime
    timezone: str
    active_days: int
    active_dates: list[str]
    weekly_frequency: float
    activities_started: int
    activities_completed: int
    activities_abandoned: int
    distinct_activities_completed: int
    completion_rate: float
    abandonment_rate: float
    journeys_started: int
    journeys_completed: int
    resumptions: int
    goals_accepted: int
    goals_completed: int
    reminders_read: int
    reminders_dismissed: int
    achievements: int
    challenge_participations: int
    active_seconds_estimated: int
    elapsed_seconds: int
    experience_ratings: int
    mean_satisfaction: float | None
    mean_usefulness: float | None
    practical_assessments_completed: int
    observed_evolution: list[PracticalEvolution]
    retention_day_7: bool | None
    retention_day_30: bool | None

class GoalSuggestion(BaseModel):
    path_id: UUID
    title: str
    target: int
    starts_at: datetime
    ends_at: datetime
    timezone: str
