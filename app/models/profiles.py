import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Profiles(Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), primary_key=True
    )

    O: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    C: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    E: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    A: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    N: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )