"""Idempotent, transactional publication of the official V2 on the existing instrument."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import SUPPORTED_COMPETENCY_CODES, V2_COMPETENCY_CODES
from app.db.session import SessionLocal
from app.models.assessment import AssessmentInstrument, AssessmentVersion, Question, QuestionOption, QuestionCompetency
from app.models.competency import Competency
from app.repositories.assessment_session_repository import get_questionnaire
from app.seed import INSTRUMENT_ID, INSTRUMENT_NAME, ensure_values
from app.services.assessment_versioning import validate_v2_questionnaire, V2_QUESTION_CODES

SEED_PATH = Path(__file__).with_name("seed_data") / "assessment_v2.json"


def existing_instrument(db: Session) -> AssessmentInstrument:
    matches = list(db.scalars(select(AssessmentInstrument).where(
        (AssessmentInstrument.id == INSTRUMENT_ID) | (AssessmentInstrument.name == INSTRUMENT_NAME),
    ).with_for_update()).all())
    if len(matches) != 1 or not matches[0].is_active:
        raise ValueError("V2 requires one active existing SoftSkills instrument; run/review app.seed first")
    return matches[0]


def seed_competencies(db: Session, entries: list[dict]) -> dict[str, Competency]:
    if [entry["code"] for entry in entries] != list(V2_COMPETENCY_CODES):
        raise ValueError("V2 seed must contain the nine official competencies in order")
    result = {}
    for entry in entries:
        competency = db.scalar(select(Competency).where(Competency.code == entry["code"]))
        if competency is None:
            if entry["code"] in SUPPORTED_COMPETENCY_CODES:
                raise ValueError("Run app.seed first; existing V1 competencies must be reused")
            competency = Competency(id=uuid5(NAMESPACE_URL, f"softskills-lab/competency/{entry['code']}"), **entry)
            db.add(competency)
            db.flush()
        ensure_values(competency, entry | {"is_active": True})
        result[entry["code"]] = competency
    return result


def seed_question(
    db: Session, version: AssessmentVersion, entry: dict, competency: Competency,
) -> None:
    fields = {key: entry[key] for key in ("code", "text", "sort_order")}
    fields |= {"is_required": True, "is_active": True}
    question = db.scalar(select(Question).where(
        Question.assessment_version_id == version.id, Question.code == entry["code"],
    ))
    if question is None:
        if version.status != "draft":
            raise ValueError(f"Published V2 is incomplete: {entry['code']}")
        question = Question(id=uuid5(version.id, entry["code"]), assessment_version_id=version.id, **fields)
        db.add(question)
        db.flush()
    ensure_values(question, fields)
    options = list(db.scalars(select(QuestionOption).where(QuestionOption.question_id == question.id)))
    if len({option.sort_order for option in options}) != len(options) or any(o.sort_order not in range(1, 5) for o in options):
        raise ValueError(f"Conflicting options in V2: {entry['code']}")
    if [option['value'] for option in entry['options']] != [0, 1, 2, 3]:
        raise ValueError(f"Invalid V2 seed option scale: {entry['code']}")
    for expected in entry["options"]:
        option = next((o for o in options if o.sort_order == expected["sort_order"]), None)
        if option is None:
            if version.status != "draft":
                raise ValueError(f"Published V2 is missing an option: {entry['code']}")
            option = QuestionOption(id=uuid5(question.id, str(expected["sort_order"])), question_id=question.id, **expected)
            db.add(option)
        else:
            ensure_values(option, expected)
    links = list(db.scalars(select(QuestionCompetency).where(QuestionCompetency.question_id == question.id)))
    expected_link = {"competency_id": competency.id, "weight": 1, "reverse_scored": False}
    if not links and version.status == "draft":
        db.add(QuestionCompetency(question_id=question.id, **expected_link))
    elif len(links) == 1:
        ensure_values(links[0], expected_link)
    else:
        raise ValueError(f"Conflicting/missing competency association: {entry['code']}")
    db.flush()


def seed_assessment_v2(db: Session) -> AssessmentVersion:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    if [entry["code"] for entry in data["questions"]] != list(V2_QUESTION_CODES):
        raise ValueError("V2 question codes/order do not match the specification")
    instrument = existing_instrument(db)
    competencies = seed_competencies(db, data["competencies"])
    version = db.scalar(select(AssessmentVersion).where(
        AssessmentVersion.instrument_id == instrument.id, AssessmentVersion.version == 2,
    ))
    if version is None:
        version = AssessmentVersion(id=uuid5(instrument.id, "assessment-v2"), instrument_id=instrument.id,
                                    version=2, title=INSTRUMENT_NAME, status="draft")
        db.add(version)
        db.flush()
    ensure_values(version, {"title": INSTRUMENT_NAME, "description": None})
    if version.status not in ("draft", "published"):
        raise ValueError("V2 is retired; seed will not republish it")
    existing_codes = set(db.scalars(select(Question.code).where(Question.assessment_version_id == version.id)))
    if existing_codes - set(V2_QUESTION_CODES):
        raise ValueError("V2 contains unexpected questions; nothing was overwritten")
    for entry in data["questions"]:
        seed_question(db, version, entry, competencies[entry["competency"]])
    validate_v2_questionnaire(db, *get_questionnaire(db, version.id))
    if version.status == "draft":
        version.status = "published"
        version.published_at = datetime.now(timezone.utc)
    elif version.published_at is None:
        raise ValueError("Published V2 is missing published_at; review the existing record")
    db.flush()
    return version


def main() -> None:
    with SessionLocal.begin() as db:
        version_id = seed_assessment_v2(db).id
    print(f"Assessment V2 ready: {version_id}; 9 competencies, 27 questions, 108 options")


if __name__ == "__main__":
    main()
