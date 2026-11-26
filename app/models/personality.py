"""IPIP personality factors, separate from recommendable competencies."""
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PersonalityTrait(Base):
    __tablename__ = "personality_traits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class QuestionTrait(Base):
    __tablename__ = "question_traits"
    __table_args__ = (CheckConstraint("weight = 1", name="ck_question_trait_unit_weight"),)

    # A question has at most one trait, enforced even for direct SQL writers.
    question_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("questions.id"), primary_key=True)
    trait_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("personality_traits.id"), nullable=False, index=True)
    weight: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=1)
    # Metadata only: option values already contain negative item keying.
    reverse_keyed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AssessmentTraitScore(Base):
    __tablename__ = "assessment_trait_scores"
    __table_args__ = (
        UniqueConstraint("assessment_result_id", "trait_id", name="uq_result_trait"),
        CheckConstraint("raw_score BETWEEN 10 AND 50", name="ck_trait_raw_range"),
        CheckConstraint("normalized_score BETWEEN 0 AND 100", name="ck_trait_normalized_range"),
        CheckConstraint("centered_score BETWEEN -1 AND 1", name="ck_trait_centered_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    assessment_result_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("assessment_results.id"), nullable=False, index=True)
    trait_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("personality_traits.id"), nullable=False, index=True)
    raw_score: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    normalized_score: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    centered_score: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
