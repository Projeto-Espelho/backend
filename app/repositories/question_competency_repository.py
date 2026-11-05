from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import QuestionCompetency


def create_question_competency(db: Session, link: QuestionCompetency) -> QuestionCompetency:
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def get_question_competency(
    db: Session, question_id: UUID, competency_id: UUID,
) -> QuestionCompetency | None:
    return db.get(QuestionCompetency, (question_id, competency_id))


def get_question_competencies(db: Session, question_id: UUID) -> list[QuestionCompetency]:
    return list(db.scalars(select(QuestionCompetency).where(
        QuestionCompetency.question_id == question_id,
    ).order_by(QuestionCompetency.competency_id)).all())
