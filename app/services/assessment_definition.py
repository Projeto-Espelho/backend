"""Version dispatch: a historical session always retains its instrument."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import ASSESSMENT_V2_TRAIT_CODES, OFFICIAL_ASSESSMENT_VERSION
from app.core.errors import AssessmentError
from app.models.assessment import AssessmentVersion
from app.models.personality import PersonalityTrait
from app.services import assessment_definition_v1 as v1, assessment_definition_v2 as v2


def require_official_version(version: AssessmentVersion) -> None:
    if version is None or version.version != OFFICIAL_ASSESSMENT_VERSION:
        raise AssessmentError("No official V2 assessment; run python -m app.seed", 409)


def require_supported_version(version: AssessmentVersion) -> None:
    if version is None or version.version not in (1, 2):
        raise AssessmentError("Unsupported assessment version", 409)


def get_traits(db: Session) -> list[PersonalityTrait]:
    return list(db.scalars(select(PersonalityTrait).where(
        PersonalityTrait.code.in_(ASSESSMENT_V2_TRAIT_CODES),
    ).order_by(PersonalityTrait.sort_order)))


def validate_questionnaire(db: Session, questions, options, links, *, version: AssessmentVersion) -> None:
    require_supported_version(version)
    if version.version == 1:
        v1.validate_questionnaire(db, questions, options, links)
    else:
        v2.validate_questionnaire(questions, options, links, get_traits(db), version_id=version.id)
