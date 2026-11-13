from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.competency import Competency


def create_competency(
    db: Session,
    competency: Competency,
) -> Competency:
    db.add(competency)
    db.commit()
    db.refresh(competency)

    return competency


def get_competencies(
    db: Session,
) -> list[Competency]:
    statement = select(Competency).order_by(Competency.name)

    return list(db.scalars(statement).all())


def get_competency_by_id(
    db: Session,
    competency_id: UUID,
) -> Competency | None:
    return db.get(
        Competency,
        competency_id,
    )


def get_competency_by_code(
    db: Session,
    code: str,
) -> Competency | None:
    statement = select(Competency).where(Competency.code == code)

    return db.scalar(statement)


def get_competencies_by_ids(db: Session, competency_ids: list[UUID]) -> list[Competency]:
    return list(db.scalars(select(Competency).where(Competency.id.in_(competency_ids))).all())
