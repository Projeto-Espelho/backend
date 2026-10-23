from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import AssessmentInstrument


def create_assessment_instrument(
    db: Session,
    instrument: AssessmentInstrument,
) -> AssessmentInstrument:
    db.add(instrument)
    db.commit()
    db.refresh(instrument)

    return instrument


def get_assessment_instruments(
    db: Session,
) -> list[AssessmentInstrument]:
    statement = select(AssessmentInstrument).order_by(AssessmentInstrument.name)

    return list(db.scalars(statement).all())


def get_assessment_instrument_by_id(
    db: Session,
    instrument_id: UUID,
) -> AssessmentInstrument | None:
    return db.get(
        AssessmentInstrument,
        instrument_id,
    )
