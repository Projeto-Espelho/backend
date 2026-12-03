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

class LearningPath(Identity, Base):
    __tablename__ = "learning_paths"
    competency_id: Mapped[UUID] = mapped_column(ForeignKey("competencies.id"), unique=True)
    code: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text)
    objective: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (CheckConstraint("position > 0", name="ck_learning_path_position"),)

class LearningPathItem(Identity, Base):
    __tablename__ = "learning_path_items"
    path_id: Mapped[UUID] = mapped_column(ForeignKey("learning_paths.id"), index=True)
    activity_id: Mapped[UUID] = mapped_column(ForeignKey("activities.id"), unique=True)
    position: Mapped[int] = mapped_column(Integer)
    __table_args__ = (UniqueConstraint("path_id", "position", name="uq_learning_item_position"), CheckConstraint("position > 0", name="ck_learning_item_position"))

class LearningJourney(Identity, Base):
    __tablename__ = "learning_journeys"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    path_id: Mapped[UUID] = mapped_column(ForeignKey("learning_paths.id"), index=True)
    reference_result_id: Mapped[UUID] = mapped_column(ForeignKey("assessment_results.id"))
    entry_level: Mapped[int] = mapped_column(Integer)
    entry_position: Mapped[int] = mapped_column(Integer)
    # Freeze required sequence identities; adding catalog items cannot retract an earned unlock.
    required_item_ids: Mapped[list] = mapped_column(J)
    __table_args__ = (UniqueConstraint("user_id", "path_id", name="uq_learning_journey_user_path"), CheckConstraint("entry_level BETWEEN 1 AND 4 AND entry_position > 0", name="ck_learning_journey_entry"))

class PracticalForm(Identity, Base):
    __tablename__ = "practical_forms"
    competency_id: Mapped[UUID] = mapped_column(ForeignKey("competencies.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    phase: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(180))
    content: Mapped[dict] = mapped_column(J)
    content_hash: Mapped[str] = mapped_column(String(64))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (UniqueConstraint("competency_id", "version", "phase", name="uq_practical_form_version"), CheckConstraint("version > 0 AND phase IN ('initial','final')", name="ck_practical_form_version_phase"))

class PracticalSession(Identity, Base):
    __tablename__ = "practical_sessions"
    journey_id: Mapped[UUID] = mapped_column(ForeignKey("learning_journeys.id"), index=True)
    form_id: Mapped[UUID] = mapped_column(ForeignKey("practical_forms.id"))
    phase: Mapped[str] = mapped_column(String(10))
    content_hash: Mapped[str] = mapped_column(String(64))
    answers: Mapped[dict] = mapped_column(J, default=dict)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    points: Mapped[int | None] = mapped_column(Integer)
    maximum_points: Mapped[int | None] = mapped_column(Integer)
    baseline_valid: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (UniqueConstraint("journey_id", "phase", name="uq_practical_session_journey_phase"), CheckConstraint("phase IN ('initial','final')", name="ck_practical_session_phase"), CheckConstraint("(completed_at IS NULL AND points IS NULL AND maximum_points IS NULL) OR (completed_at IS NOT NULL AND maximum_points > 0 AND points BETWEEN 0 AND maximum_points)", name="ck_practical_session_result"))
