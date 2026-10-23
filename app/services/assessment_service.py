from uuid import UUID

from sqlalchemy.orm import Session

from app.models.assessment import AssessmentInstrument
from app.repositories.assessment_repository import (
    create_assessment_instrument,
    get_assessment_instrument_by_id,
    get_assessment_instruments,
)
from app.schemas.assessment import AssessmentInstrumentCreate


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
