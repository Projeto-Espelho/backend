from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AssessmentError

from app.models.assessment import (
    AssessmentInstrument,
    AssessmentVersion,
    Question,
)

from app.repositories.assessment_repository import (
    create_assessment_instrument,
    create_assessment_version,
    get_assessment_instrument_by_id,
    get_assessment_instruments,
    get_assessment_version_by_id,
    get_assessment_version_by_number,
    get_assessment_versions_by_instrument,
    create_question,
    get_question_by_code,
    get_question_by_id,
    get_questions_by_version,
)
from app.schemas.assessment import (
    AssessmentInstrumentCreate,
    AssessmentVersionCreate,
    QuestionCreate,
)


def create_new_assessment_instrument(
    db: Session,
    data: AssessmentInstrumentCreate,
) -> AssessmentInstrument:

    name = data.name.strip()

    if not name:
        raise ValueError("Assessment instrument name cannot be empty")

    instrument = AssessmentInstrument(
        name=name,
        description=data.description,
    )

    return create_assessment_instrument(
        db,
        instrument,
    )


def list_assessment_instruments(
    db: Session,
) -> list[AssessmentInstrument]:
    return get_assessment_instruments(db)


def find_assessment_instrument_by_id(
    db: Session,
    instrument_id: UUID,
) -> AssessmentInstrument:

    instrument = get_assessment_instrument_by_id(
        db,
        instrument_id,
    )

    if instrument is None:
        raise ValueError("Assessment instrument not found")

    return instrument


def create_new_assessment_version(
    db: Session,
    data: AssessmentVersionCreate,
) -> AssessmentVersion:

    instrument = get_assessment_instrument_by_id(
        db,
        data.instrument_id,
    )

    if instrument is None:
        raise ValueError("Assessment instrument not found")

    existing_version = get_assessment_version_by_number(
        db,
        data.instrument_id,
        data.version,
    )

    if existing_version is not None:
        raise ValueError("Assessment version already registered")

    title = data.title.strip() if data.title else None

    version = AssessmentVersion(
        instrument_id=data.instrument_id,
        version=data.version,
        title=title,
        description=data.description,
        status="draft",
    )

    return create_assessment_version(
        db,
        version,
    )


def list_assessment_versions(
    db: Session,
    instrument_id: UUID,
) -> list[AssessmentVersion]:

    instrument = get_assessment_instrument_by_id(
        db,
        instrument_id,
    )

    if instrument is None:
        raise ValueError("Assessment instrument not found")

    return get_assessment_versions_by_instrument(
        db,
        instrument_id,
    )


def find_assessment_version_by_id(
    db: Session,
    version_id: UUID,
) -> AssessmentVersion:

    version = get_assessment_version_by_id(
        db,
        version_id,
    )

    if version is None:
        raise ValueError("Assessment version not found")

    return version


def create_new_question(
    db: Session,
    data: QuestionCreate,
) -> Question:

    version = get_assessment_version_by_id(
        db,
        data.assessment_version_id,
    )

    if version is None:
        raise ValueError("Assessment version not found")

    if version.status != "draft":
        raise AssessmentError("Only draft assessment versions can be edited", 409)

    code = data.code.strip().upper()
    text = data.text.strip()

    if not code:
        raise ValueError("Question code cannot be empty")

    if not text:
        raise ValueError("Question text cannot be empty")

    if data.sort_order < 1:
        raise ValueError("Question sort order must be greater than zero")

    existing_question = get_question_by_code(
        db,
        data.assessment_version_id,
        code,
    )

    if existing_question is not None:
        raise ValueError("Question code already registered for this assessment version")

    question = Question(
        assessment_version_id=data.assessment_version_id,
        code=code,
        text=text,
        sort_order=data.sort_order,
        is_required=data.is_required,
    )

    return create_question(
        db,
        question,
    )


def list_questions_by_version(
    db: Session,
    assessment_version_id: UUID,
) -> list[Question]:

    version = get_assessment_version_by_id(
        db,
        assessment_version_id,
    )

    if version is None:
        raise ValueError("Assessment version not found")

    return get_questions_by_version(
        db,
        assessment_version_id,
    )


def find_question_by_id(
    db: Session,
    question_id: UUID,
) -> Question:

    question = get_question_by_id(
        db,
        question_id,
    )

    if question is None:
        raise ValueError("Question not found")

    return question
