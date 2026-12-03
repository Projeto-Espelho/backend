from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, Field
from app.schemas.learning import StrictInput

class SocialConsent(StrictInput):
    consent: bool = Field(strict=True)

class ChallengeResponse(BaseModel):
    id: UUID
    code: str
    title: str
    description: str
    target: int
    period_start: datetime
    period_end: datetime
    participants: int
    collective_count: int
    completed: bool
    joined: bool
    left: bool
    my_contribution: int
    social_enabled: bool
    recognition: list[dict[str,str | int]]

class ResearchConsent(StrictInput):
    consent: bool = Field(strict=True)
    consent_version: str = Field(min_length=1,max_length=80)

class ParticipationResponse(BaseModel):
    id: UUID
    study_id: UUID
    consent_version: str
    assigned_group: str
    assigned_at: datetime
    withdrawn_at: datetime | None
    policy_version: int

class StudyResponse(BaseModel):
    id: UUID
    code: str
    title: str
    protocol: str
    consent_version: str
    consent_text: str
    starts_at: datetime
    ends_at: datetime
    policy_version: int
    enrollment_available: bool
    participation: ParticipationResponse | None
