from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AssessmentError
from app.models.assessment import QuestionCompetency
from app.repositories import competency_repository, question_competency_repository
from app.schemas.question_competency import QuestionCompetencyCreate
from app.services.question_option_service import require_question


def create_new_question_competency(
    db: Session, data: QuestionCompetencyCreate,
) -> QuestionCompetency:
    require_question(db, data.question_id, editable=True)
    if competency_repository.get_competency_by_id(db, data.competency_id) is None:
        raise AssessmentError("Competency not found", 404)
    if question_competency_repository.get_question_competency(
        db, data.question_id, data.competency_id,
    ) is not None:
        raise AssessmentError("Question competency already registered", 409)
    try:
        return question_competency_repository.create_question_competency(
            db, QuestionCompetency(**data.model_dump()),
        )
    except IntegrityError as error:
        db.rollback()
        raise AssessmentError("Question competency conflict", 409) from error


def list_question_competencies(db: Session, question_id: UUID) -> list[QuestionCompetency]:
    require_question(db, question_id)
    return question_competency_repository.get_question_competencies(db, question_id)
