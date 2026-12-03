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

class PersuasionPolicy(Identity, Base):
    __tablename__ = "persuasion_policies"
    version: Mapped[int] = mapped_column(Integer, unique=True)
    configuration: Mapped[dict] = mapped_column(J)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("version > 0", name="ck_persuasion_policy_version"),)

class ResearchStudy(Identity, Base):
    __tablename__ = "research_studies"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    title: Mapped[str] = mapped_column(String(180))
    protocol: Mapped[str] = mapped_column(Text)
    consent_version: Mapped[str] = mapped_column(String(80))
    consent_text: Mapped[str] = mapped_column(Text)
    policy_id: Mapped[UUID] = mapped_column(ForeignKey("persuasion_policies.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (CheckConstraint("ends_at > starts_at", name="ck_research_study_period"),)

class ResearchParticipation(Identity, Base):
    __tablename__ = "research_participations"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    study_id: Mapped[UUID] = mapped_column(ForeignKey("research_studies.id"), index=True)
    pseudonym: Mapped[UUID] = mapped_column(Uuid, default=uuid4, unique=True)
    consent_version: Mapped[str] = mapped_column(String(80))
    consent_text_hash: Mapped[str] = mapped_column(String(64))
    assigned_group: Mapped[str] = mapped_column(String(20))
    policy_id: Mapped[UUID] = mapped_column(ForeignKey("persuasion_policies.id"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("user_id", "study_id", name="uq_research_participation"), CheckConstraint("assigned_group IN ('control','experimental')", name="ck_research_group"))

class PersuasiveProfile(Identity, Base):
    __tablename__ = "persuasive_profiles"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    reference_result_id: Mapped[UUID | None] = mapped_column(ForeignKey("assessment_results.id"))
    policy_id: Mapped[UUID] = mapped_column(ForeignKey("persuasion_policies.id"))
    participation_id: Mapped[UUID | None] = mapped_column(ForeignKey("research_participations.id"))
    input_hash: Mapped[str] = mapped_column(String(64))
    configuration: Mapped[dict] = mapped_column(J)
    __table_args__ = (UniqueConstraint("user_id", "input_hash", name="uq_persuasive_profile_input"),)
