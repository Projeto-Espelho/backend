from collections import Counter

from sqlalchemy.orm import Session

from app.core.development import SUPPORTED_COMPETENCY_CODES, OFFICIAL_ASSESSMENT_VERSION
from app.core.errors import AssessmentError
from app.models.assessment import AssessmentVersion, Question, QuestionOption, QuestionCompetency
from app.repositories.competency_repository import get_competencies_by_ids

QUESTION_PREFIXES = dict(zip(("CRI", "RES", "CRIT", "TEM", "EST", "LID", "COM", "MOT", "ASS"), SUPPORTED_COMPETENCY_CODES))
QUESTION_CODES = tuple(f"{prefix}_{number:02d}" for number in range(1, 4) for prefix in QUESTION_PREFIXES)


def require_official_version(version: AssessmentVersion) -> None:
    if version is None or version.version != OFFICIAL_ASSESSMENT_VERSION:
        raise AssessmentError("Assessment is not the official version; run the official seed on a clean database", 409)


def validate_questionnaire(
    db: Session, questions: list[Question], options: list[QuestionOption], links: list[QuestionCompetency],
) -> None:
    if (len(questions) != 27 or [q.code for q in questions] != list(QUESTION_CODES)
            or [q.sort_order for q in questions] != list(range(1, 28))):
        raise AssessmentError("Official assessment requires exactly the 27 official questions", 409)
    competencies = {c.id: c.code for c in get_competencies_by_ids(db, [link.competency_id for link in links])}
    counts: Counter[str] = Counter()
    for question in questions:
        choices = [option for option in options if option.question_id == question.id]
        associations = [link for link in links if link.question_id == question.id]
        expected_code = QUESTION_PREFIXES[question.code.split("_")[0]]
        if not question.is_required or not question.is_active:
            raise AssessmentError("Official assessment questions must be active and required", 409)
        if len(choices) != 4 or sorted(option.value for option in choices) != [0, 1, 2, 3]:
            raise AssessmentError("Official assessment questions require exactly four options with values 0..3", 409)
        if len(associations) != 1:
            raise AssessmentError("Official assessment requires exactly one competency per question", 409)
        link = associations[0]
        if competencies.get(link.competency_id) != expected_code or link.weight != 1 or link.reverse_scored:
            raise AssessmentError("Invalid Official assessment competency association, weight or reverse scoring", 409)
        counts[expected_code] += 1
    if counts != Counter({code: 3 for code in SUPPORTED_COMPETENCY_CODES}):
        raise AssessmentError("Official assessment requires three questions for each of the nine competencies", 409)
