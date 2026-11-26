"""Recommendation V2: six inferred skills, including 100."""
from app.core.development import ASSESSMENT_V2_COMPETENCY_CODES
from app.services.recommendation_matching import select_recommendations as select_matching

ALGORITHM_VERSION = "v2"


def select_recommendations(scores, candidates, completed_activity_ids):
    return select_matching(scores, candidates, completed_activity_ids,
                           competency_codes=ASSESSMENT_V2_COMPETENCY_CODES, include_max_score=True)
