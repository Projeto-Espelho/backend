from collections import Counter

from sqlalchemy.orm import Session

from app.core.development import V2_COMPETENCY_CODES
from app.core.errors import AssessmentError
from app.models.assessment import AssessmentVersion, Question, QuestionOption, QuestionCompetency
from app.repositories.competency_repository import get_competencies_by_ids

V2_PREFIXES = dict(zip(("CRI", "RES", "CRIT", "TEM", "EST", "LID", "COM", "MOT", "ASS"), V2_COMPETENCY_CODES))
V2_QUESTION_CODES = tuple(f"{prefix}_{number:02d}" for number in range(1, 4) for prefix in V2_PREFIXES)


def resolve_scoring_version(version: AssessmentVersion) -> str:
    if version.version not in (1, 2):
        raise AssessmentError("Assessment version has no supported scoring rules", 409)
    return f"v{version.version}"


def validate_v2_questionnaire(
    db: Session, questions: list[Question], options: list[QuestionOption], links: list[QuestionCompetency],
) -> None:
    if len(questions) != 27 or {q.code for q in questions} != set(V2_QUESTION_CODES):
        raise AssessmentError("V2 requires exactly the 27 official questions", 409)
    competencies = {c.id: c.code for c in get_competencies_by_ids(db, [link.competency_id for link in links])}
    counts: Counter[str] = Counter()
    for question in questions:
        choices = [option for option in options if option.question_id == question.id]
        associations = [link for link in links if link.question_id == question.id]
        expected_code = V2_PREFIXES[question.code.split("_")[0]]
        if not question.is_required or not question.is_active:
            raise AssessmentError("V2 questions must be active and required", 409)
        if len(choices) != 4 or sorted(option.value for option in choices) != [0, 1, 2, 3]:
            raise AssessmentError("V2 questions require exactly four options with values 0..3", 409)
        if len(associations) != 1:
            raise AssessmentError("V2 requires exactly one competency per question", 409)
        link = associations[0]
        if competencies.get(link.competency_id) != expected_code or link.weight != 1 or link.reverse_scored:
            raise AssessmentError("Invalid V2 competency association, weight or reverse scoring", 409)
        counts[expected_code] += 1
    if counts != Counter({code: 3 for code in V2_COMPETENCY_CODES}):
        raise AssessmentError("V2 requires three questions for each of the nine competencies", 409)
