"""Run `python -m app.seed` after `alembic upgrade head`.

The JSON is an exact snapshot of the prototype questions and competency text.
Existing records are reused and verified, never silently rewritten. All changes
are committed together; conflicts roll back and require a new version or review.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.assessment import (
    AssessmentInstrument, AssessmentVersion, Question, QuestionOption, QuestionCompetency,
)
from app.models.competency import Competency

SEED_PATH = Path(__file__).with_name("seed_data") / "assessment_v1.json"
INSTRUMENT_NAME = "Avaliação de Soft Skills"
INSTRUMENT_ID = uuid5(NAMESPACE_URL, "softskills-lab/assessment/initial")


def ensure_values(record: object, expected: dict) -> None:
    for field, value in expected.items():
        if getattr(record, field) != value:
            raise ValueError(f"Seed conflict: {type(record).__name__}.{field}; existing data was not changed")


def seed_assessment(db: Session) -> AssessmentVersion:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    competencies = {}
    for entry in data["competencies"]:
        competency = db.scalar(select(Competency).where(Competency.code == entry["code"]))
        if competency is None:
            competency = Competency(**entry)
            db.add(competency)
            db.flush()
        else:
            ensure_values(competency, entry | {"is_active": True})
        competencies[entry["code"]] = competency

    instrument = db.get(AssessmentInstrument, INSTRUMENT_ID)
    if instrument is None:
        instrument = db.execute(select(AssessmentInstrument).where(
            AssessmentInstrument.name == INSTRUMENT_NAME,
        )).scalar_one_or_none()
    if instrument is None:
        instrument = AssessmentInstrument(id=INSTRUMENT_ID, name=INSTRUMENT_NAME, is_active=True)
        db.add(instrument)
        db.flush()
    ensure_values(instrument, {"name": INSTRUMENT_NAME, "is_active": True})
    version = db.scalar(select(AssessmentVersion).where(
        AssessmentVersion.instrument_id == instrument.id, AssessmentVersion.version == 1,
    ))
    if version is None:
        version = AssessmentVersion(instrument_id=instrument.id, version=1,
                                    title=INSTRUMENT_NAME, status="draft")
        db.add(version)
        db.flush()
    if version.status not in ("draft", "published"):
        raise ValueError("Seed version is retired; it will not be republished")
    published = version.status == "published"
    expected_codes = {f"Q{entry['id']}" for entry in data["questions"]}
    actual_codes = set(db.scalars(select(Question.code).where(
        Question.assessment_version_id == version.id,
    )))
    if actual_codes - expected_codes:
        raise ValueError("Seed version contains unexpected questions")
    for position, entry in enumerate(data["questions"], 1):
        fields = dict(assessment_version_id=version.id, code=f"Q{entry['id']}",
                      text=entry["text"], sort_order=position, is_required=True, is_active=True)
        question = db.scalar(select(Question).where(
            Question.assessment_version_id == version.id, Question.code == fields["code"],
        ))
        if question is None:
            if published:
                raise ValueError("Published seed is incomplete; create a new version")
            question = Question(**fields)
            db.add(question)
            db.flush()
        else:
            ensure_values(question, fields)
        existing = list(db.scalars(select(QuestionOption).where(QuestionOption.question_id == question.id)))
        if any(option.sort_order not in range(1, 5) for option in existing) or len({o.sort_order for o in existing}) != len(existing):
            raise ValueError("Seed question contains unexpected or duplicate options")
        for order, option in enumerate(entry["options"], 1):
            fields = dict(label=option["text"], value=option["score"], sort_order=order)
            found = next((o for o in existing if o.sort_order == order), None)
            if found is None:
                if published:
                    raise ValueError("Published seed is incomplete; create a new version")
                db.add(QuestionOption(question_id=question.id, **fields))
            else:
                ensure_values(found, fields)
        links = list(db.scalars(select(QuestionCompetency).where(QuestionCompetency.question_id == question.id)))
        fields = dict(competency_id=competencies[entry["competency"]].id, weight=1, reverse_scored=False)
        if not links:
            if published:
                raise ValueError("Published seed is incomplete; create a new version")
            db.add(QuestionCompetency(question_id=question.id, **fields))
        elif len(links) == 1:
            ensure_values(links[0], fields)
        else:
            raise ValueError("Seed question contains unexpected competency associations")
        db.flush()
    if not published:
        version.status = "published"
        version.published_at = datetime.now(timezone.utc)
    db.flush()
    return version


def main() -> None:
    with SessionLocal.begin() as db:
        version = seed_assessment(db)
        version_id = version.id
    print(f"Assessment v1 ready: {version_id} (3 competencies, 6 questions, 24 options)")


if __name__ == "__main__":
    main()
