"""Publish IPIP Version 2 atomically; never consolidate or rewrite Version 1."""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select, delete, func, text
from sqlalchemy.orm import Session

from app.core.development import ASSESSMENT_V2_COMPETENCY_CODES, ASSESSMENT_V2_TRAIT_CODES, OFFICIAL_ASSESSMENT_VERSION
from app.db.session import SessionLocal
from app.models.assessment import AssessmentInstrument, AssessmentVersion, Question, QuestionOption, QuestionCompetency, AssessmentSession, AssessmentResponse
from app.models.personality import PersonalityTrait, QuestionTrait
from app.repositories.assessment_session_repository import get_questionnaire
from app.seed_common import ensure_values, seed_competencies
from app.services.assessment_definition import validate_questionnaire
from app.services.assessment_definition_v2 import QUESTION_CODES, QUESTION_PREFIXES

SEED_PATH = Path(__file__).with_name("seed_data") / "assessment.json"
INSTRUMENT_NAME = "Avaliação de Soft Skills"
INSTRUMENT_ID = uuid5(NAMESPACE_URL, "softskills-lab/assessment/initial")
OPTION_LABELS = (
    "Discordo totalmente", "Discordo parcialmente", "Nem concordo nem discordo",
    "Concordo parcialmente", "Concordo totalmente",
)


def load_definition() -> dict:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    if (data["version"] != OFFICIAL_ASSESSMENT_VERSION
            or [e["code"] for e in data["traits"]] != list(ASSESSMENT_V2_TRAIT_CODES)
            or [e["code"] for e in data["competencies"]] != list(ASSESSMENT_V2_COMPETENCY_CODES)
            or [e["code"] for e in data["questions"]] != list(QUESTION_CODES)
            or [e["sort_order"] for e in data["questions"]] != list(range(1, 51))):
        raise ValueError("V2 seed must contain the official 5 traits, 6 skills and 50 ordered IPIP questions")
    for entry in data["questions"]:
        negative = entry["aspect"] == "Chave negativa (-)"
        if (entry["aspect"] not in ("Chave positiva (+)", "Chave negativa (-)")
                or entry["reverse_keyed"] is not negative
                or entry["trait"] != QUESTION_PREFIXES[entry["code"].split("_")[0]]
                or [o["label"] for o in entry["options"]] != list(OPTION_LABELS)
                or [o["sort_order"] for o in entry["options"]] != [1, 2, 3, 4, 5]
                or [o["value"] for o in entry["options"]] != ([5, 4, 3, 2, 1] if negative else [1, 2, 3, 4, 5])):
            raise ValueError(f"Invalid IPIP seed keying, trait or options: {entry['code']}")
    return data


def existing_instrument(db: Session) -> AssessmentInstrument:
    # Serialize even the first publication, before an instrument row exists.
    if db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(82410327)"))
    matches = list(db.scalars(select(AssessmentInstrument).where(
        (AssessmentInstrument.id == INSTRUMENT_ID) | (AssessmentInstrument.name == INSTRUMENT_NAME),
    ).with_for_update()))
    if len(matches) > 1:
        raise ValueError("Ambiguous official instrument; review existing data")
    if matches:
        ensure_values(matches[0], {"name": INSTRUMENT_NAME, "is_active": True})
        return matches[0]
    instrument = AssessmentInstrument(id=INSTRUMENT_ID, name=INSTRUMENT_NAME, is_active=True)
    db.add(instrument)
    db.flush()
    return instrument


def seed_traits(db: Session, entries: list[dict]) -> dict[str, PersonalityTrait]:
    traits = {}
    for order, entry in enumerate(entries, 1):
        values = entry | {"sort_order": order, "is_active": True}
        if entry["code"] == "imaginacao":
            values["description"] = "Fator IPIP Intellect/Imagination; proxy operacional de O (Abertura à experiência) na matriz do projeto."
        trait = db.scalar(select(PersonalityTrait).where(PersonalityTrait.code == entry["code"]))
        if trait is None:
            trait = PersonalityTrait(id=uuid5(NAMESPACE_URL, f"softskills-lab/trait/{entry['code']}"), **values)
            db.add(trait)
            db.flush()
        else:
            ensure_values(trait, values)
        traits[entry["code"]] = trait
    return traits


def definition_matches(db: Session, version: AssessmentVersion, entries: list[dict], traits: dict) -> bool:
    questions, options, links = get_questionnaire(db, version.id)
    if (len(questions) != 50 or len(options) != 250 or len(links) != 50
            or version.title != INSTRUMENT_NAME or version.description is not None
            or (version.status == "published" and version.published_at is None)):
        return False
    ids = [q.id for q in questions]
    if db.scalar(select(func.count()).select_from(QuestionCompetency).where(QuestionCompetency.question_id.in_(ids))):
        return False
    by_question = {link.question_id: link for link in links}
    for question, entry in zip(questions, entries):
        if any(getattr(question, key) != entry[key] for key in ("code", "text", "sort_order")):
            return False
        if not question.is_required or not question.is_active:
            return False
        choices = sorted((o for o in options if o.question_id == question.id), key=lambda o: o.sort_order)
        if [{key: getattr(o, key) for key in ("label", "value", "sort_order")} for o in choices] != entry["options"]:
            return False
        link = by_question.get(question.id)
        if (link is None or link.trait_id != traits[entry["trait"]].id
                or link.weight != 1 or link.reverse_keyed != entry["reverse_keyed"]):
            return False
    return True


def require_unused_version(db: Session, version: AssessmentVersion) -> None:
    question_ids = select(Question.id).where(Question.assessment_version_id == version.id)
    option_ids = select(QuestionOption.id).where(QuestionOption.question_id.in_(question_ids))
    sessions = db.scalar(select(func.count()).select_from(AssessmentSession).where(
        AssessmentSession.assessment_version_id == version.id,
    ))
    responses = db.scalar(select(func.count()).select_from(AssessmentResponse).where(
        AssessmentResponse.question_id.in_(question_ids) | AssessmentResponse.option_id.in_(option_ids),
    ))
    if sessions or responses:
        raise ValueError(
            f"V2 definition is incompatible and has {sessions} session(s), {responses} response(s). "
            "Nothing was deleted. Use a clean development database or review existing data. V1 is never converted."
        )


def rebuild_unused_definition(db: Session, version: AssessmentVersion, entries: list[dict], traits: dict) -> None:
    require_unused_version(db, version)
    ids = select(Question.id).where(Question.assessment_version_id == version.id)
    for model in (QuestionTrait, QuestionCompetency, QuestionOption):
        db.execute(delete(model).where(model.question_id.in_(ids)))
    db.execute(delete(Question).where(Question.assessment_version_id == version.id))
    db.flush()
    for entry in entries:
        question = Question(
            id=uuid5(version.id, entry["code"]), assessment_version_id=version.id,
            **{key: entry[key] for key in ("code", "text", "sort_order")}, is_required=True, is_active=True,
        )
        db.add(question)
        db.flush()
        for option in entry["options"]:
            db.add(QuestionOption(id=uuid5(question.id, str(option["sort_order"])), question_id=question.id, **option))
        db.add(QuestionTrait(question_id=question.id, trait_id=traits[entry["trait"]].id,
                             weight=1, reverse_keyed=entry["reverse_keyed"]))
    version.title = INSTRUMENT_NAME
    version.description = None
    version.status = "draft"
    version.published_at = None
    db.flush()


def seed_assessment(db: Session) -> AssessmentVersion:
    data = load_definition()
    instrument = existing_instrument(db)
    # Only V2 is selected for editing. No operation targets a historical version.
    version = db.scalar(select(AssessmentVersion).where(
        AssessmentVersion.instrument_id == instrument.id, AssessmentVersion.version == OFFICIAL_ASSESSMENT_VERSION,
    ).with_for_update())
    if version is None:
        version = AssessmentVersion(id=uuid5(instrument.id, "assessment-2"), instrument_id=instrument.id,
                                    version=2, title=INSTRUMENT_NAME, status="draft")
        db.add(version)
        db.flush()
    if version.status not in ("draft", "published"):
        raise ValueError("V2 is retired; seed will not republish it")
    traits = seed_traits(db, data["traits"])
    seed_competencies(db, data["competencies"])
    if not definition_matches(db, version, data["questions"], traits):
        rebuild_unused_definition(db, version, data["questions"], traits)
    validate_questionnaire(db, *get_questionnaire(db, version.id), version=version)
    if version.status == "draft":
        version.status = "published"
        version.published_at = datetime.now(timezone.utc)
    db.flush()
    return version


def main() -> None:
    try:
        with SessionLocal.begin() as db:
            seed_assessment(db)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Assessment V2 published: 50 questions, 250 options, 5 traits, 50 trait links, 6 soft skills")


if __name__ == "__main__":
    main()
