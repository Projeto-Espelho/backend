import uuid

from sqlalchemy import Uuid, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UsersRewards(Base):
    __tablename__ = "users_rewards"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
        index=True,
    )

    rewards_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rewards.id", ondelete="CASCADE"),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )
