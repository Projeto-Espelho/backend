"""Recommendation V1: historical nine skills, excluding 100."""
from app.core.development import ASSESSMENT_V1_COMPETENCY_CODES
from app.services.recommendation_matching import select_recommendations as select_matching

ALGORITHM_VERSION = "v1"


def select_recommendations(scores, candidates, completed_activity_ids):
    return select_matching(scores, candidates, completed_activity_ids,
                           competency_codes=ASSESSMENT_V1_COMPETENCY_CODES, include_max_score=False)
