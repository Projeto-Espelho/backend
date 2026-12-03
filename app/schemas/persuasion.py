from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel,Field,field_validator
from app.schemas.learning import StrictInput

class PreferencePatch(StrictInput):
    personalization_enabled: bool | None = Field(None, strict=True)
    reminders_enabled: bool | None = Field(None, strict=True)
    reminders_per_week: int | None = Field(None, strict=True, ge=0, le=3)
    timezone: str | None = Field(None, min_length=1,max_length=80)
    quiet_start: int | None = Field(None, strict=True,ge=0,le=23)
    quiet_end: int | None = Field(None, strict=True,ge=0,le=23)
    goals_enabled: bool | None = Field(None,strict=True)
    rewards_enabled: bool | None = Field(None,strict=True)
    social_enabled: bool | None = Field(None,strict=True)
    public_recognition: bool | None = Field(None,strict=True)
    public_alias: str | None = Field(None,pattern=r'^[a-zA-Z0-9_-]{3,30}$')
    reduced_stimulation: bool | None = Field(None,strict=True)

    @field_validator('timezone')
    @classmethod
    def timezone_valid(cls,value):
        if value:
            try:ZoneInfo(value)
            except (ZoneInfoNotFoundError,ValueError):raise ValueError('Unknown IANA timezone')
        return value

class PreferenceResponse(BaseModel):
    personalization_enabled: bool
    reminders_enabled: bool
    reminders_per_week: int
    timezone: str
    quiet_start: int
    quiet_end: int
    goals_enabled: bool
    rewards_enabled: bool
    social_enabled: bool
    public_recognition: bool
    public_alias: str | None
    reduced_stimulation: bool

class SelectedStrategy(BaseModel):
    code: str
    category: str
    message: str
    reason: str

class PersuasiveProfileResponse(BaseModel):
    id: UUID
    reference_result_id: UUID | None
    policy_version: int
    mode: str
    participation_id: UUID | None
    generated_at: datetime
    strategies: list[SelectedStrategy]
    trait_bands: dict[str,str]
    preferences: PreferenceResponse
    reminders_per_week: int
    suggested_weekly_target: int
    social_optional: bool
    interpretation: str

class StrategyExposure(StrictInput):
    profile_id: UUID
    strategy_code: str = Field(min_length=1,max_length=80)
    action: str = Field(pattern='^(presented|used)$')
    request_key: str = Field(min_length=1,max_length=80,pattern=r'^[a-zA-Z0-9_-]+$')
