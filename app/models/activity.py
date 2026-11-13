import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base


class Activity(Base):
    __tablename__ = "activities"

    __table_args__ = (
        UniqueConstraint("code", "version", name="uq_activity_code_version"),
        CheckConstraint("level BETWEEN 1 AND 4", name="ck_activity_level"),
        CheckConstraint("version > 0", name="ck_activity_version"),
        CheckConstraint(
            "(code IS NULL AND version IS NULL AND level IS NULL) OR "
            "(code IS NOT NULL AND version IS NOT NULL AND level IS NOT NULL)",
            name="ck_activity_versioned_metadata",
        ),
    )

    code: Mapped[str | None] = mapped_column(String(160), nullable=True)
    version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), nullable=True)

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    title: Mapped[str] = mapped_column(
        String(180),
        nullable=False,
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    instructions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    difficulty: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    estimated_minutes: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    activity_type: Mapped[str | None] = mapped_column(
        String(40),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class ActivityCompetency(Base):
    __tablename__ = "activity_competencies"

    activity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("activities.id"),
        primary_key=True,
    )

    competency_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("competencies.id"),
        primary_key=True,
    )

    weight: Mapped[Decimal] = mapped_column(
        Numeric(10, 4),
        nullable=False,
        default=1,
    )
