import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RecommendationRun(Base):
    __tablename__ = "recommendation_runs"

    __table_args__ = (
        UniqueConstraint(
            "assessment_result_id",
            "algorithm_version",
            name="uq_recommendation_result_algorithm",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    assessment_result_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("assessment_results.id"),
        nullable=False,
        index=True,
    )

    algorithm_version: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class RecommendationItem(Base):
    __tablename__ = "recommendation_items"

    __table_args__ = (
        UniqueConstraint(
            "recommendation_run_id",
            "activity_id",
            name="uq_recommendation_activity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    recommendation_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("recommendation_runs.id"),
        nullable=False,
        index=True,
    )

    activity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("activities.id"),
        nullable=False,
    )

    competency_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("competencies.id"),
        nullable=False,
    )

    priority: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    recommendation_score: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4),
        nullable=True,
    )

    reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
