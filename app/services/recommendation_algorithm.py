"""Official six-skill recommendation with exact competency/level matching."""
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.core.development import ASSESSMENT_COMPETENCY_CODES
from app.core.errors import DevelopmentError
from app.models.activity import Activity, ActivityCompetency
from app.models.assessment import AssessmentResultScore
from app.models.competency import Competency
from app.models.recommendation import RecommendationItem
from app.services.activity_execution import is_ready
from app.services.assessment_levels import score_level

ALGORITHM_VERSION = "v1"
MAX_RECOMMENDATIONS = 3
MAX_NORMALIZED_SCORE = Decimal("100")
SCORE_PRECISION = Decimal("0.0001")
MAX_STORED_SCORE = Decimal("999999.9999")


def recommendation_score(normalized_score: Decimal, weight: Decimal) -> Decimal:
    if not normalized_score.is_finite() or not 0 <= normalized_score <= MAX_NORMALIZED_SCORE:
        raise DevelopmentError("Invalid persisted normalized score", 409)
    if not weight.is_finite() or weight <= 0:
        raise DevelopmentError("Activity competency weight must be positive", 409)
    score = ((MAX_NORMALIZED_SCORE - normalized_score) * weight).quantize(
        SCORE_PRECISION, rounding=ROUND_HALF_UP,
    )
    if score > MAX_STORED_SCORE:
        raise DevelopmentError("Recommendation score exceeds database precision", 409)
    return score


def select_recommendations(
    scores: list[tuple[AssessmentResultScore, Competency]],
    candidates: list[tuple[Activity, ActivityCompetency]],
    completed_activity_ids: set[UUID],
) -> list[RecommendationItem]:
    if (len(scores) != len(ASSESSMENT_COMPETENCY_CODES) or {competency.code for _, competency in scores} != set(ASSESSMENT_COMPETENCY_CODES)
            or len({score.competency_id for score, _ in scores}) != len(ASSESSMENT_COMPETENCY_CODES)
            or any(score.competency_id != competency.id for score, competency in scores)):
        raise DevelopmentError("Recommendation requires exactly one score for each of the six official competencies", 409)
    for score, _ in scores:
        recommendation_score(score.normalized_score, Decimal(1))
    ordered = sorted(scores, key=lambda row: (row[0].normalized_score, ASSESSMENT_COMPETENCY_CODES.index(row[1].code)))
    items: list[RecommendationItem] = []
    selected: set[UUID] = set()
    for score, competency in ordered:
        if not competency.is_active:
            continue
        label, level = score_level(score.normalized_score)
        available = [(activity, link) for activity, link in candidates
                     if link.competency_id == competency.id and activity.level == level
                     and activity.is_active and activity.id not in selected and is_ready(activity)]
        unfinished = [(activity, link) for activity, link in available if activity.id not in completed_activity_ids]
        ranked = [(recommendation_score(score.normalized_score, link.weight), activity)
                  for activity, link in (unfinished or available)]
        if not ranked:
            continue
        ranked.sort(key=lambda row: (-row[0], row[1].code, -row[1].version, str(row[1].id)))
        value, activity = ranked[0]
        reason = (f"{competency.name}: score {format(score.normalized_score.normalize(), 'f')}%, "
                  f"nível {level} ({label}); atividade da mesma competência e nível.")
        if activity.id in completed_activity_ids:
            reason += " Repetição sugerida porque não há atividade inédita disponível neste nível."
        items.append(RecommendationItem(activity_id=activity.id, competency_id=competency.id,
                                        priority=len(items) + 1, recommendation_score=value, reason=reason))
        selected.add(activity.id)
        if len(items) == MAX_RECOMMENDATIONS:
            break
    return items
