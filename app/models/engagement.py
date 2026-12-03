"""Persisted learning definitions and user state; behavioral scores stay independent."""
from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, Uuid, func, Index, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base

J = JSON().with_variant(JSONB(), "postgresql")

class Identity:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

class LearningPreference(Base):
    __tablename__ = "learning_preferences"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    personalization_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    reminders_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    reminders_per_week: Mapped[int] = mapped_column(Integer, default=3)
    timezone: Mapped[str] = mapped_column(String(80), default="America/Sao_Paulo")
    quiet_start: Mapped[int] = mapped_column(Integer, default=22)
    quiet_end: Mapped[int] = mapped_column(Integer, default=8)
    goals_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    rewards_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    social_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    public_recognition: Mapped[bool] = mapped_column(Boolean, default=False)
    public_alias: Mapped[str | None] = mapped_column(String(30), unique=True)
    reduced_stimulation: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    __table_args__ = (CheckConstraint("reminders_per_week BETWEEN 0 AND 3 AND quiet_start BETWEEN 0 AND 23 AND quiet_end BETWEEN 0 AND 23", name="ck_learning_preferences_limits"), CheckConstraint("NOT public_recognition OR (social_enabled AND public_alias IS NOT NULL)", name="ck_learning_preferences_recognition"))

class LearningGoal(Identity, Base):
    __tablename__ = "learning_goals"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    request_key: Mapped[str] = mapped_column(String(80))
    path_id: Mapped[UUID | None] = mapped_column(ForeignKey("learning_paths.id"))
    title: Mapped[str] = mapped_column(String(180))
    target: Mapped[int] = mapped_column(Integer)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(80))
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "request_key", name="uq_learning_goal_request"), CheckConstraint("target BETWEEN 1 AND 100 AND ends_at > starts_at", name="ck_learning_goal_period"))

class LearningReminder(Identity, Base):
    __tablename__ = "learning_reminders"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    dedup_key: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text)
    context: Mapped[dict] = mapped_column(J)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "dedup_key", name="uq_learning_reminder_dedup"), Index("ix_reminder_user_available", "user_id", "available_at"))

class AchievementDefinition(Identity, Base):
    __tablename__ = "achievement_definitions"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)

class UserAchievement(Identity, Base):
    __tablename__ = "user_achievements"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    achievement_id: Mapped[UUID] = mapped_column(ForeignKey("achievement_definitions.id"))
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),)

class LearningChallenge(Identity, Base):
    __tablename__ = "learning_challenges"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    target: Mapped[int] = mapped_column(Integer)
    path_id: Mapped[UUID | None] = mapped_column(ForeignKey("learning_paths.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("target > 0", name="ck_learning_challenge_target"),)

class ChallengeParticipation(Identity, Base):
    __tablename__ = "challenge_participations"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("learning_challenges.id"), index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "challenge_id", "period_start", name="uq_challenge_participation_period"), CheckConstraint("period_end > period_start", name="ck_challenge_participation_period"))

class EngagementEvent(Identity, Base):
    __tablename__ = "engagement_events"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    dedup_key: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(60), index=True)
    context: Mapped[dict] = mapped_column(J, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "dedup_key", name="uq_engagement_event_dedup"), Index("ix_engagement_user_time", "user_id", "occurred_at"))

class InteractionSession(Identity, Base):
    __tablename__ = "interaction_sessions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    attempt_id: Mapped[UUID | None] = mapped_column(ForeignKey("activity_attempts.id"))
    last_signal_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_sequence: Mapped[int] = mapped_column(Integer, default=0)
    active_seconds: Mapped[int] = mapped_column(Integer, default=0)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("active_seconds >= 0 AND last_sequence >= 0", name="ck_interaction_values"), Index("uq_interaction_open_user", "user_id", unique=True, postgresql_where=text("closed_at IS NULL"), sqlite_where=text("closed_at IS NULL")))

class ExperienceRating(Identity, Base):
    __tablename__ = "experience_ratings"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("activity_attempts.id"), unique=True)
    usefulness: Mapped[int] = mapped_column(Integer)
    clarity: Mapped[int] = mapped_column(Integer)
    satisfaction: Mapped[int] = mapped_column(Integer)
    relevance: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(String(2000))
    __table_args__ = (CheckConstraint("usefulness BETWEEN 1 AND 5 AND clarity BETWEEN 1 AND 5 AND satisfaction BETWEEN 1 AND 5 AND relevance BETWEEN 1 AND 5", name="ck_experience_ratings_range"),)
