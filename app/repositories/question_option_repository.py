from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import QuestionOption


def create_question_option(db: Session, option: QuestionOption) -> QuestionOption:
    db.add(option)
    db.commit()
    db.refresh(option)
    return option


def get_question_option_by_id(db: Session, option_id: UUID) -> QuestionOption | None:
    return db.get(QuestionOption, option_id)


def get_question_options(db: Session, question_id: UUID) -> list[QuestionOption]:
    return list(db.scalars(select(QuestionOption).where(
        QuestionOption.question_id == question_id,
    ).order_by(QuestionOption.sort_order, QuestionOption.id)).all())
