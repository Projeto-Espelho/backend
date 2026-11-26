"""Structural IPIP invariants shared by publication, API and scoring."""
from collections import Counter
from uuid import UUID

from app.core.development import ASSESSMENT_V2_TRAIT_CODES
from app.core.errors import AssessmentError
from app.models.assessment import Question, QuestionOption
from app.models.personality import PersonalityTrait, QuestionTrait

QUESTION_PREFIXES = dict(zip(("EXT", "AGR", "CON", "EST", "INT"), ASSESSMENT_V2_TRAIT_CODES))
QUESTION_CODES = tuple(f"{prefix}_{number:02d}" for prefix in QUESTION_PREFIXES for number in range(1, 11))


def validate_questionnaire(
    questions: list[Question], options: list[QuestionOption], links: list[QuestionTrait],
    traits: list[PersonalityTrait], *, version_id: UUID,
) -> None:
    ids = {q.id for q in questions}
    if (len(questions) != 50 or len(ids) != 50
            or [q.code for q in questions] != list(QUESTION_CODES)
            or [q.sort_order for q in questions] != list(range(1, 51))
            or any(q.assessment_version_id != version_id or not q.is_required or not q.is_active for q in questions)):
        raise AssessmentError("V2 requires the 50 active, required IPIP questions in official order and version", 409)
    if (len(traits) != 5 or {t.code for t in traits} != set(ASSESSMENT_V2_TRAIT_CODES)
            or len({t.id for t in traits}) != 5 or any(not t.is_active for t in traits)):
        raise AssessmentError("V2 requires exactly the five IPIP traits", 409)
    if len(links) != 50 or {link.question_id for link in links} != ids:
        raise AssessmentError("V2 requires exactly one trait association per question", 409)
    if len(options) != 250 or len({o.id for o in options}) != 250 or {o.question_id for o in options} != ids:
        raise AssessmentError("V2 requires exactly 250 distinct options belonging to its questions", 409)
    trait_codes = {t.id: t.code for t in traits}
    associations = {link.question_id: link for link in links}
    counts: Counter[str] = Counter()
    for question in questions:
        choices = [o for o in options if o.question_id == question.id]
        link = associations[question.id]
        code = QUESTION_PREFIXES[question.code.split("_")[0]]
        if trait_codes.get(link.trait_id) != code or link.weight != 1:
            raise AssessmentError("V2 question trait or weight is invalid", 409)
        if (len(choices) != 5 or sorted(o.value for o in choices) != [1, 2, 3, 4, 5]
                or sorted(o.sort_order for o in choices) != [1, 2, 3, 4, 5]):
            raise AssessmentError("V2 requires five options with values and sort orders exactly 1..5", 409)
        counts[code] += 1
    if counts != Counter({code: 10 for code in ASSESSMENT_V2_TRAIT_CODES}):
        raise AssessmentError("V2 requires ten questions per trait", 409)
