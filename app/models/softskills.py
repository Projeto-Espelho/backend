import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SoftSkills(Base):
    __tablename__ = "softskills"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    profile_timestamp: Mapped[datetime] = mapped_column(
        ForeignKey("profiles.timestamp", ondelete="CASCADE"), nullable=False, primary_key=True
    )

    time_management: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    assertiveness: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    communication: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    motivation: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    stress_management: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )