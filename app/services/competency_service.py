from uuid import UUID

from sqlalchemy.orm import Session

from app.models.competency import Competency
from app.repositories.competency_repository import (
    create_competency,
    get_competencies,
    get_competency_by_code,
    get_competency_by_id,
)
from app.schemas.competency import CompetencyCreate


def create_new_competency(
    db: Session,
    data: CompetencyCreate,
) -> Competency:

    code = data.code.strip().lower()
    name = data.name.strip()

    existing_competency = get_competency_by_code(
        db,
        code,
    )

    if existing_competency is not None:
        raise ValueError("Competency code already registered")

    competency = Competency(
        code=code,
        name=name,
        description=data.description,
    )

    return create_competency(
        db,
        competency,
    )


def list_competencies(
    db: Session,
) -> list[Competency]:
    return get_competencies(db)


def find_competency_by_id(
    db: Session,
    competency_id: UUID,
) -> Competency:

    competency = get_competency_by_id(
        db,
        competency_id,
    )

    if competency is None:
        raise ValueError("Competency not found")

    return competency
