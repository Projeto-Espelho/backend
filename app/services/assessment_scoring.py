"""Small dispatcher; existing results are never recalculated on read."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import ASSESSMENT_V1_COMPETENCY_CODES, ASSESSMENT_V2_COMPETENCY_CODES
from app.core.errors import AssessmentError
from app.models.assessment import AssessmentVersion
from app.models.competency import Competency
from app.services import assessment_scoring_v1 as v1, assessment_scoring_v2 as v2
from app.services.assessment_definition import get_traits, require_supported_version
from app.services.assessment_levels import LEVELS, score_level
# Preserve the old pure scorer import for historical callers.
from app.services.assessment_scoring_v1 import calculate_scores

COMPETENCY_CODES_BY_SCORING_VERSION = {"v1": ASSESSMENT_V1_COMPETENCY_CODES, "v2": ASSESSMENT_V2_COMPETENCY_CODES}


def competency_codes(scoring_version: str) -> tuple[str, ...]:
    try:
        return COMPETENCY_CODES_BY_SCORING_VERSION[scoring_version]
    except KeyError as error:
        raise AssessmentError("Unsupported scoring version", 409) from error


def calculate_version_scores(db: Session, version: AssessmentVersion, questions, options, links, responses):
    require_supported_version(version)
    if version.version == 1:
        return v1.SCORING_VERSION, v1.calculate_scores(questions, options, links, responses), []
    competencies = list(db.scalars(select(Competency).where(Competency.code.in_(ASSESSMENT_V2_COMPETENCY_CODES))))
    scores, traits = v2.calculate_scores(questions, options, links, responses, get_traits(db), competencies,
                                        version_id=version.id)
    return v2.SCORING_VERSION, scores, traits
