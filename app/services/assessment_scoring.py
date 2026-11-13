"""The single official scoring rule: three 0..3 responses per competency."""
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.core.development import SUPPORTED_COMPETENCY_CODES
from app.core.errors import AssessmentError
from app.models.assessment import Question, QuestionOption, QuestionCompetency, AssessmentResponse, AssessmentResultScore
from app.services.assessment_definition import QUESTION_CODES

SCORING_VERSION = "v1"
LEVELS = ((75, "Avançado", 4), (50, "Intermediário", 3), (25, "Em desenvolvimento", 2), (0, "Inicial", 1))
COMPETENCY_ORDER = {code: index for index, code in enumerate(SUPPORTED_COMPETENCY_CODES)}


def score_level(percent: Decimal) -> tuple[str, int]:
    if not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("Normalized score must be finite and between 0 and 100")
    for minimum, label, number in LEVELS:
        if percent >= minimum:
            return label, number
    raise ValueError("Invalid normalized score")


def calculate_scores(
    questions: list[Question], options: list[QuestionOption],
    links: list[QuestionCompetency], responses: list[AssessmentResponse],
) -> list[AssessmentResultScore]:
    question_ids = {q.id for q in questions}
    if len(questions) != 27 or len(question_ids) != 27 or {q.code for q in questions} != set(QUESTION_CODES):
        raise AssessmentError("Official assessment requires exactly 27 questions", 409)
    if len(responses) != 27 or {r.question_id for r in responses} != question_ids:
        raise AssessmentError("All 27 required questions must be answered")
    if len(links) != 27 or {link.question_id for link in links} != question_ids:
        raise AssessmentError("Official assessment requires one association per question", 409)
    counts = Counter(link.competency_id for link in links)
    if len(counts) != 9 or any(count != 3 for count in counts.values()):
        raise AssessmentError("Official assessment requires three questions per competency", 409)
    choices = defaultdict(list)
    for option in options:
        choices[option.question_id].append(option)
    associations = {link.question_id: link for link in links}
    answers = {r.question_id: r.option_id for r in responses}
    totals: dict[UUID, Decimal] = defaultdict(Decimal)
    for question in questions:
        link = associations[question.id]
        if (not question.is_active or not question.is_required or link.weight != 1 or link.reverse_scored
                or sorted(o.value for o in choices[question.id]) != [0, 1, 2, 3]):
            raise AssessmentError("Invalid official question scale or association", 409)
        chosen = next((o for o in choices[question.id] if o.id == answers[question.id]), None)
        if chosen is None:
            raise AssessmentError("Stored option does not belong to question", 409)
        totals[link.competency_id] += Decimal(chosen.value)
    scores = []
    for competency_id, raw in totals.items():
        percent = (raw / 9 * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        scores.append(AssessmentResultScore(competency_id=competency_id, raw_score=raw,
                                           normalized_score=percent, level=score_level(percent)[0]))
    return scores
