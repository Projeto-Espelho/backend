from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import ACTIVE_ATTEMPT_STATUSES, DEVELOPMENT_COMPETENCY_CODES
from app.models.activity import Activity
from app.models.competency import Competency
from app.models.progress import ActivityAttempt
from app.models.recommendation import RecommendationItem
from app.models.user import User


def lock_user_for_start(db: Session, user_id: UUID) -> None:
    # Serialize starts across different items/runs for the same user and activity.
    db.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()


def get_active_attempt(db: Session, user_id: UUID, activity_id: UUID) -> ActivityAttempt | None:
    return db.scalar(select(ActivityAttempt).where(
        ActivityAttempt.user_id == user_id, ActivityAttempt.activity_id == activity_id,
        ActivityAttempt.status.in_(ACTIVE_ATTEMPT_STATUSES),
    ).order_by(ActivityAttempt.created_at, ActivityAttempt.id).limit(1).with_for_update())


def get_owned_attempt(
    db: Session, attempt_id: UUID, user_id: UUID, *, lock: bool = False,
) -> ActivityAttempt | None:
    statement = select(ActivityAttempt).where(
        ActivityAttempt.id == attempt_id, ActivityAttempt.user_id == user_id,
    )
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement)


def save_attempt(db: Session, attempt: ActivityAttempt) -> ActivityAttempt:
    try:
        db.add(attempt)
        db.flush()
        from app.services.learning_effects import synchronize_attempt
        synchronize_attempt(db, attempt)
        db.commit()
        db.refresh(attempt)
        return attempt
    except Exception:
        db.rollback()
        raise


def get_completed_activity_ids(db: Session, user_id: UUID) -> set[UUID]:
    return set(db.scalars(select(ActivityAttempt.activity_id).where(
        ActivityAttempt.user_id == user_id, ActivityAttempt.status == "completed",
    ).distinct()).all())


def get_history(
    db: Session, user_id: UUID, attempt_id: UUID | None = None,
) -> list[tuple[ActivityAttempt, Activity, Competency | None]]:
    statement = select(ActivityAttempt, Activity, Competency).join(
        Activity, Activity.id == ActivityAttempt.activity_id,
    ).outerjoin(RecommendationItem, RecommendationItem.id == ActivityAttempt.recommendation_item_id).outerjoin(
        Competency,
        (Competency.id == RecommendationItem.competency_id)
        & Competency.code.in_(DEVELOPMENT_COMPETENCY_CODES),
    ).where(ActivityAttempt.user_id == user_id).order_by(
        ActivityAttempt.created_at.desc(), ActivityAttempt.id,
    )
    if attempt_id is not None:
        statement = statement.where(ActivityAttempt.id == attempt_id)
    return [(attempt, activity, competency) for attempt, activity, competency in db.execute(statement)]


def get_supported_competencies(db: Session) -> list[Competency]:
    return list(db.scalars(select(Competency).where(
        Competency.code.in_(DEVELOPMENT_COMPETENCY_CODES),
    ).order_by(Competency.code)).all())
