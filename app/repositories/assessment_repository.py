from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import (
    AssessmentInstrument,
    AssessmentVersion,
)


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
    statement = select(AssessmentInstrument).order_by(
        AssessmentInstrument.name
    )

    return list(
        db.scalars(statement).all()
    )


def get_assessment_instrument_by_id(
    db: Session,
    instrument_id: UUID,
) -> AssessmentInstrument | None:
    return db.get(
        AssessmentInstrument,
        instrument_id,
    )


def create_assessment_version(
    db: Session,
    version: AssessmentVersion,
) -> AssessmentVersion:
    db.add(version)
    db.commit()
    db.refresh(version)

    return version


def get_assessment_version_by_id(
    db: Session,
    version_id: UUID,
) -> AssessmentVersion | None:
    return db.get(
        AssessmentVersion,
        version_id,
    )


def get_assessment_versions_by_instrument(
    db: Session,
    instrument_id: UUID,
) -> list[AssessmentVersion]:
    statement = (
        select(AssessmentVersion)
        .where(
            AssessmentVersion.instrument_id == instrument_id
        )
        .order_by(
            AssessmentVersion.version
        )
    )

    return list(
        db.scalars(statement).all()
    )


def get_assessment_version_by_number(
    db: Session,
    instrument_id: UUID,
    version: int,
) -> AssessmentVersion | None:
    statement = select(AssessmentVersion).where(
        AssessmentVersion.instrument_id == instrument_id,
        AssessmentVersion.version == version,
    )

    return db.scalar(statement)