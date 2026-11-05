from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AssessmentError
from app.models.assessment import Question, QuestionOption
from app.repositories import assessment_repository, question_option_repository
from app.schemas.question_option import QuestionOptionCreate


def require_question(db: Session, question_id: UUID, *, editable: bool = False) -> Question:
    question = assessment_repository.get_question_by_id(db, question_id)
    if question is None:
        raise AssessmentError("Question not found", 404)
    if editable:
        version = assessment_repository.get_assessment_version_by_id(
            db, question.assessment_version_id,
        )
        if version.status != "draft":
            raise AssessmentError("Only draft assessment versions can be edited", 409)
    return question


def create_new_question_option(db: Session, data: QuestionOptionCreate) -> QuestionOption:
    require_question(db, data.question_id, editable=True)
    return question_option_repository.create_question_option(
        db, QuestionOption(**data.model_dump()),
    )


def list_question_options(db: Session, question_id: UUID) -> list[QuestionOption]:
    require_question(db, question_id)
    return question_option_repository.get_question_options(db, question_id)


def find_question_option(db: Session, option_id: UUID) -> QuestionOption:
    option = question_option_repository.get_question_option_by_id(db, option_id)
    if option is None:
        raise AssessmentError("Question option not found", 404)
    return option
