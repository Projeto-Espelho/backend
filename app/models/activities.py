import uuid

from sqlalchemy import String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    __tablename__ = "activities"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    softskill_target: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    strategy: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    profile_target: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
