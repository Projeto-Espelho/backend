from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import DevelopmentError
from app.models.activity import Activity
from app.repositories import activity_repository as repository
from app.schemas.activity import ActivityCompetencyResponse, ActivityCompetencySummary, ActivityResponse


def serialize_activities(db: Session, activities: list[Activity], *, include_content: bool = True) -> dict[UUID, ActivityResponse]:
    associations: dict[UUID, list[ActivityCompetencyResponse]] = {a.id: [] for a in activities}
    for link, competency in repository.get_activity_competencies(db, list(associations)):
        associations[link.activity_id].append(ActivityCompetencyResponse(
            competency=ActivityCompetencySummary.model_validate(competency), weight=link.weight,
        ))
    return {activity.id: ActivityResponse(
        id=activity.id, code=activity.code, version=activity.version, level=activity.level,
        content=activity.content if include_content else None, title=activity.title, description=activity.description,
        instructions=activity.instructions, difficulty=activity.difficulty,
        estimated_minutes=activity.estimated_minutes, activity_type=activity.activity_type,
        is_active=activity.is_active, created_at=activity.created_at, updated_at=activity.updated_at,
        competencies=associations[activity.id],
    ) for activity in activities}


def list_activities(db: Session) -> list[ActivityResponse]:
    return list(serialize_activities(db, repository.get_active_activities(db)).values())


def find_activity(db: Session, activity_id: UUID) -> ActivityResponse:
    activities = repository.get_active_activities(db, activity_id)
    if not activities:
        raise DevelopmentError("Activity not found", 404)
    return serialize_activities(db, activities)[activity_id]
