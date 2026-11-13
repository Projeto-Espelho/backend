"""Idempotent, transactional publication of the official assessment version 1."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select, delete, func, text
from sqlalchemy.orm import Session

from app.core.development import SUPPORTED_COMPETENCY_CODES, OFFICIAL_ASSESSMENT_VERSION
from app.models.assessment import AssessmentInstrument, AssessmentVersion, Question, QuestionOption, QuestionCompetency, AssessmentSession, AssessmentResponse
from app.models.competency import Competency
from app.repositories.assessment_session_repository import get_questionnaire
from app.seed_common import ensure_values
from app.services.assessment_definition import validate_questionnaire, QUESTION_CODES

SEED_PATH = Path(__file__).with_name("seed_data") / "assessment.json"


INSTRUMENT_NAME = "Avaliação de Soft Skills"
INSTRUMENT_ID = uuid5(NAMESPACE_URL, "softskills-lab/assessment/initial")


def existing_instrument(db: Session) -> AssessmentInstrument:
    # Also serialize first publication when the instrument row does not exist yet.
    db.execute(text("SELECT pg_advisory_xact_lock(82410327)"))
    matches = list(db.scalars(select(AssessmentInstrument).where(
        (AssessmentInstrument.id == INSTRUMENT_ID) | (AssessmentInstrument.name == INSTRUMENT_NAME),
    ).with_for_update()))
    if len(matches) > 1:
        raise ValueError("Ambiguous official instrument; review existing data")
    if matches:
        instrument = matches[0]
        ensure_values(instrument, {"name": INSTRUMENT_NAME, "is_active": True})
        return instrument
    instrument = AssessmentInstrument(id=INSTRUMENT_ID, name=INSTRUMENT_NAME, is_active=True)
    db.add(instrument)
    db.flush()
    return instrument


def prepare_version(db: Session, instrument: AssessmentInstrument, *, consolidate_unused: bool) -> AssessmentVersion:
    versions = list(db.scalars(select(AssessmentVersion).where(
        AssessmentVersion.instrument_id == instrument.id,
    ).order_by(AssessmentVersion.version).with_for_update()))
    version = next((v for v in versions if v.version == OFFICIAL_ASSESSMENT_VERSION), None)
    codes = {v.id: set(db.scalars(select(Question.code).where(Question.assessment_version_id == v.id))) for v in versions}
    prototype_codes = {f"Q{number}" for number in range(1, 7)}
    prototype = version is not None and codes[version.id] == prototype_codes
    extras = [v for v in versions if v.version != OFFICIAL_ASSESSMENT_VERSION]
    if prototype or extras:
        # Never reinterpret user data, even when the caller believes it to be development data.
        ids = [v.id for v in versions]
        questions = select(Question.id).where(Question.assessment_version_id.in_(ids))
        sessions = db.scalar(select(func.count()).select_from(AssessmentSession).where(AssessmentSession.assessment_version_id.in_(ids)))
        responses = db.scalar(select(func.count()).select_from(AssessmentResponse).where(AssessmentResponse.question_id.in_(questions)))
        if sessions or responses:
            raise ValueError(f"Official consolidation blocked: {sessions} session(s), {responses} response(s) depend on existing assessment data. "
                             "Nothing was deleted. Use a clean development database or review/reset development data explicitly; see README.")
        if not consolidate_unused:
            raise ValueError("Unused development assessment found. Review the database, then explicitly run python -m app.seed --consolidate-unused; nothing was deleted.")
        if any(v.version != 2 or codes[v.id] != set(QUESTION_CODES) for v in extras):
            raise ValueError("Unknown assessment version/content; automatic consolidation refused")
        targets = extras + ([version] if prototype else [])
        if any(v.status not in ("draft", "published") for v in targets):
            raise ValueError("Retired content is not converted by the official seed")
        question_ids = select(Question.id).where(Question.assessment_version_id.in_([v.id for v in targets]))
        db.execute(delete(QuestionCompetency).where(QuestionCompetency.question_id.in_(question_ids)))
        db.execute(delete(QuestionOption).where(QuestionOption.question_id.in_(question_ids)))
        db.execute(delete(Question).where(Question.assessment_version_id.in_([v.id for v in targets])))
        for extra in extras:
            db.delete(extra)
        if prototype:
            version.status = "draft"
            version.published_at = None
        db.flush()
    if version is None:
        version = AssessmentVersion(id=uuid5(instrument.id, "assessment-1"), instrument_id=instrument.id,
                                    version=OFFICIAL_ASSESSMENT_VERSION, title=INSTRUMENT_NAME, status="draft")
        db.add(version)
        db.flush()
    return version


def seed_competencies(db: Session, entries: list[dict]) -> dict[str, Competency]:
    if [entry["code"] for entry in entries] != list(SUPPORTED_COMPETENCY_CODES):
        raise ValueError("Official assessment seed must contain the nine official competencies in order")
    result = {}
    for entry in entries:
        competency = db.scalar(select(Competency).where(Competency.code == entry["code"]))
        if competency is None:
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
            raise ValueError(f"Published official assessment is incomplete: {entry['code']}")
        question = Question(id=uuid5(version.id, entry["code"]), assessment_version_id=version.id, **fields)
        db.add(question)
        db.flush()
    ensure_values(question, fields)
    options = list(db.scalars(select(QuestionOption).where(QuestionOption.question_id == question.id)))
    if len({option.sort_order for option in options}) != len(options) or any(o.sort_order not in range(1, 5) for o in options):
        raise ValueError(f"Conflicting options in official assessment: {entry['code']}")
    if [option['value'] for option in entry['options']] != [0, 1, 2, 3]:
        raise ValueError(f"Invalid official assessment seed option scale: {entry['code']}")
    for expected in entry["options"]:
        option = next((o for o in options if o.sort_order == expected["sort_order"]), None)
        if option is None:
            if version.status != "draft":
                raise ValueError(f"Published official assessment is missing an option: {entry['code']}")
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


def seed_assessment(db: Session, *, consolidate_unused: bool = False) -> AssessmentVersion:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    if data["version"] != OFFICIAL_ASSESSMENT_VERSION or [entry["code"] for entry in data["questions"]] != list(QUESTION_CODES):
        raise ValueError("Official assessment question codes/order do not match the specification")
    instrument = existing_instrument(db)
    version = prepare_version(db, instrument, consolidate_unused=consolidate_unused)
    competencies = seed_competencies(db, data["competencies"])
    ensure_values(version, {"title": INSTRUMENT_NAME, "description": None})
    if version.status not in ("draft", "published"):
        raise ValueError("Official assessment is retired; seed will not republish it")
    existing_codes = set(db.scalars(select(Question.code).where(Question.assessment_version_id == version.id)))
    if existing_codes - set(QUESTION_CODES):
        raise ValueError("Official assessment contains unexpected questions; nothing was overwritten")
    for entry in data["questions"]:
        seed_question(db, version, entry, competencies[entry["competency"]])
    validate_questionnaire(db, *get_questionnaire(db, version.id))
    if version.status == "draft":
        version.status = "published"
        version.published_at = datetime.now(timezone.utc)
    elif version.published_at is None:
        raise ValueError("Published official assessment is missing published_at; review the existing record")
    db.flush()
    return version
