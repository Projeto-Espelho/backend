from uuid import UUID

from sqlalchemy.orm import Session

from app.models.assessment import (
    AssessmentInstrument,
    AssessmentVersion,
)
from app.repositories.assessment_repository import (
    create_assessment_instrument,
    create_assessment_version,
    get_assessment_instrument_by_id,
    get_assessment_instruments,
    get_assessment_version_by_id,
    get_assessment_version_by_number,
    get_assessment_versions_by_instrument,
)
from app.schemas.assessment import (
    AssessmentInstrumentCreate,
    AssessmentVersionCreate,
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
