from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import V2_COMPETENCY_CODES, SUPPORTED_COMPETENCY_CODES
from app.models.activity import Activity, ActivityCompetency
from app.models.competency import Competency


def get_active_activities(db: Session, activity_id: UUID | None = None) -> list[Activity]:
    eligible_ids = select(ActivityCompetency.activity_id).join(Competency).where(
        Competency.code.in_(V2_COMPETENCY_CODES), Competency.is_active.is_(True),
    )
    statement = select(Activity).where(
        Activity.is_active.is_(True), Activity.id.in_(eligible_ids),
    ).order_by(Activity.title, Activity.id)
    if activity_id is not None:
        statement = statement.where(Activity.id == activity_id)
    return list(db.scalars(statement).all())


def get_activity_by_id(db: Session, activity_id: UUID) -> Activity | None:
    # History must retain the details of an activity even after deactivation.
    return db.get(Activity, activity_id)


def get_activity_competencies(
    db: Session, activity_ids: Sequence[UUID],
) -> list[tuple[ActivityCompetency, Competency]]:
    statement = select(ActivityCompetency, Competency).join(Competency).where(
        ActivityCompetency.activity_id.in_(activity_ids),
        Competency.code.in_(V2_COMPETENCY_CODES),
    ).order_by(Competency.code, Competency.id)
    return [(link, competency) for link, competency in db.execute(statement)]


def get_activity_competency(
    db: Session, activity_id: UUID, competency_id: UUID,
) -> ActivityCompetency | None:
    return db.get(ActivityCompetency, (activity_id, competency_id))


def get_recommendation_candidates(
    db: Session, competency_ids: Sequence[UUID], *, algorithm_version: str = "v1",
) -> list[tuple[Activity, ActivityCompetency]]:
    statement = select(Activity, ActivityCompetency).join(ActivityCompetency).join(
        Competency, Competency.id == ActivityCompetency.competency_id,
    ).where(
        Activity.is_active.is_(True), Competency.is_active.is_(True),
        Competency.code.in_(V2_COMPETENCY_CODES if algorithm_version == "v2" else SUPPORTED_COMPETENCY_CODES),
        ActivityCompetency.competency_id.in_(competency_ids),
    )
    return [(activity, link) for activity, link in db.execute(statement)]
