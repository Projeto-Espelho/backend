from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.core.errors import AssessmentError
from app.models.assessment import (
    Question, QuestionOption, QuestionCompetency, AssessmentResponse, AssessmentResultScore,
)

SCORING_VERSION = "v1"
LEVELS = (
    (75, "Avançado", 4), (50, "Intermediário", 3),
    (25, "Em desenvolvimento", 2), (0, "Inicial", 1),
)
# Preserve the prototype's display order and tie-breaking for the initial instrument.
COMPETENCY_ORDER = {"criatividade": 0, "resolucao": 1, "critico": 2}


def score_level(percent: Decimal) -> tuple[str, int]:
    for minimum, label, number in LEVELS:
        if percent >= minimum:
            return label, number
    raise ValueError("Normalized score cannot be negative")


def calculate_scores(
    questions: list[Question], options: list[QuestionOption],
    links: list[QuestionCompetency], responses: list[AssessmentResponse],
    *, scoring_version: str = SCORING_VERSION,
) -> list[AssessmentResultScore]:
    """Weighted min/max normalization; reverse(value) = min + max - value.

    V1 retains integer Math.round behavior. V2 uses hundredths: raw / 9 * 100
    with the validated official questionnaire (three 0..3 items per competency).
    An unanswered optional question contributes its minimum effective score (0%).
    Raw scores retain the weighted effective values, before min/max normalization.
    """
    if scoring_version not in ("v1", "v2"):
        raise AssessmentError("Unsupported scoring version", 409)
    precision = Decimal("0.01") if scoring_version == "v2" else Decimal("1")
    by_question = defaultdict(list)
    for option in options:
        by_question[option.question_id].append(option)
    associations = defaultdict(list)
    for link in links:
        associations[link.question_id].append(link)
    answers = {response.question_id: response.option_id for response in responses}
    totals: dict[UUID, list[Decimal]] = {}
    if not questions:
        raise AssessmentError("Assessment has no active questions", 409)
    for question in questions:
        choices = by_question[question.id]
        if not choices or not associations[question.id]:
            raise AssessmentError("Assessment question has no options or competencies", 409)
        minimum = min(option.value for option in choices)
        maximum = max(option.value for option in choices)
        if minimum == maximum:
            raise AssessmentError("Assessment question requires a non-constant scoring scale", 409)
        chosen_id = answers.get(question.id)
        chosen = next((option for option in choices if option.id == chosen_id), None)
        if chosen_id is not None and chosen is None:
            raise AssessmentError("Stored option does not belong to question", 409)
        if question.is_required and chosen is None:
            raise AssessmentError("All required questions must be answered")
        for link in associations[question.id]:
            weight = Decimal(link.weight)
            if not weight.is_finite() or weight <= 0:
                raise AssessmentError("Assessment competency weight must be positive", 409)
            effective = minimum if chosen is None else chosen.value
            if chosen is not None and link.reverse_scored:
                effective = minimum + maximum - effective
            bucket = totals.setdefault(link.competency_id, [Decimal(0), Decimal(0), Decimal(0)])
            bucket[0] += effective * weight
            bucket[1] += minimum * weight
            bucket[2] += maximum * weight
    scores = []
    for competency_id, (raw, minimum, maximum) in totals.items():
        percent = ((raw - minimum) / (maximum - minimum) * 100).quantize(
            precision, rounding=ROUND_HALF_UP,
        )
        if abs(raw) >= Decimal("1000000"):
            raise AssessmentError("Weighted score exceeds database precision", 409)
        scores.append(AssessmentResultScore(
            competency_id=competency_id, raw_score=raw, normalized_score=percent,
            level=score_level(percent)[0],
        ))
    return scores
