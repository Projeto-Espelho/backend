import uuid
from datetime import datetime, timedelta

from sqlalchemy import DateTime, String, Interval, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Logs(Base):
    __tablename__ = "logs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), primary_key=True
    )

    duration: Mapped[timedelta] = mapped_column(
        Interval,
        nullable=False,
    )

    event: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
