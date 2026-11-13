from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.core.development import SUPPORTED_COMPETENCY_CODES
from app.core.errors import DevelopmentError
from app.models.activity import Activity, ActivityCompetency
from app.models.assessment import AssessmentResultScore
from app.models.competency import Competency
from app.models.recommendation import RecommendationItem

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
    """At most one activity per supported competency; missing coverage is skipped.

    Competency need takes precedence over cross-competency activity weights.
    Prefer unfinished candidates; completed ones are a fallback only. A selected
    activity is never reused within this run, even if it covers multiple skills.
    """
    scoped_scores = [(score, competency) for score, competency in scores
                     if competency.code in SUPPORTED_COMPETENCY_CODES and competency.is_active]
    if not scoped_scores:
        raise DevelopmentError("Result has no supported active competency scores", 409)
    for score, _ in scoped_scores:
        recommendation_score(score.normalized_score, Decimal("1"))
    scoped_scores.sort(key=lambda row: (
        row[0].normalized_score, SUPPORTED_COMPETENCY_CODES.index(row[1].code), str(row[1].id),
    ))
    items: list[RecommendationItem] = []
    selected: set[UUID] = set()
    for score, competency in scoped_scores:
        available = [(activity, link) for activity, link in candidates
                     if link.competency_id == competency.id and activity.is_active
                     and activity.id not in selected]
        unfinished = [(activity, link) for activity, link in available
                      if activity.id not in completed_activity_ids]
        ranked = [(recommendation_score(score.normalized_score, link.weight), activity, link)
                  for activity, link in (unfinished or available)]
        if not ranked:
            continue
        ranked.sort(key=lambda row: (-row[0], -row[2].weight, row[1].title.casefold(), str(row[1].id)))
        value, activity, _ = ranked[0]
        percent = format(score.normalized_score.normalize(), "f")
        reason = (f"{competency.name} foi priorizada por apresentar score normalizado de {percent}%.")
        if activity.id in completed_activity_ids:
            reason += " Repetição sugerida porque não há alternativa inédita disponível nesta seleção."
        items.append(RecommendationItem(
            activity_id=activity.id, competency_id=competency.id,
            priority=len(items) + 1, recommendation_score=value, reason=reason,
        ))
        selected.add(activity.id)
        if len(items) == MAX_RECOMMENDATIONS:
            break
    return items
