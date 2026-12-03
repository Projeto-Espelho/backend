"""Publish the complete official catalog without overwriting conflicting data."""
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import ACTIVITY_CATALOG_COMPETENCY_CODES
from app.db.session import SessionLocal
from app.models.activity import Activity, ActivityCompetency
from app.models.competency import Competency
from app.schemas.activity_content import ActivityContent
from app.seed_common import ensure_values
from app.services.activity_execution import read_content

SEED_PATH = Path(__file__).with_name("seed_data") / "activities.json"


def validate_catalog(entries: list[dict]) -> None:
    """Require exactly one current executable activity per official skill/level."""
    expected = Counter({(code, level): 1 for code in ACTIVITY_CATALOG_COMPETENCY_CODES for level in range(1, 5)})
    if (Counter((entry["competency"], entry["level"]) for entry in entries) != expected
            or len({entry["code"] for entry in entries}) != 24):
        raise ValueError("Official catalog requires 24 unique activities, one per competency/level")
    for entry in entries:
        if (not isinstance(entry["code"], str) or not entry["code"].strip()
                or type(entry["version"]) is not int or entry["version"] < 1
                or type(entry["level"]) is not int
                or entry["is_active"] is not True or Decimal(entry["weight"]) != 1):
            raise ValueError("Official activities require a code, positive version, active status and unit weight")
        content = ActivityContent.model_validate(entry["content"])
        if (content.status != "ready" or content.completion_mode != "required_steps"
                or not any(step.type == entry["activity_type"] for step in content.steps)):
            raise ValueError(f"Official activity requires ready executable content: {entry['code']}")


def activity_values(entry: dict) -> dict:
    return {key: entry[key] for key in (
        "code", "version", "level", "title", "description", "instructions",
        "difficulty", "estimated_minutes", "activity_type", "is_active",
    )} | {"content": ActivityContent.model_validate(entry["content"]).model_dump(mode="json")}


def seed_activities(db: Session) -> list[Activity]:
    entries = json.loads(SEED_PATH.read_text(encoding="utf-8"))["activities"]
    validate_catalog(entries)
    competencies = {c.code: c for c in db.scalars(
        select(Competency).order_by(Competency.id).with_for_update(),
    )}
    if set(competencies) != set(ACTIVITY_CATALOG_COMPETENCY_CODES) or any(not c.is_active for c in competencies.values()):
        raise ValueError("Official catalog requires exactly six active competencies; use a clean database and python -m app.seed")
    existing = {(a.code, a.version): a for a in db.scalars(
        select(Activity).order_by(Activity.id).with_for_update(),
    )}
    current = {entry["code"]: entry for entry in entries}
    historical = []
    for (code, version), activity in existing.items():
        entry = current.get(code)
        if entry is None or version is None or version > entry["version"]:
            raise ValueError("Existing activities conflict with the official catalog; no data was changed")
        if version < entry["version"]:
            links = list(db.scalars(select(ActivityCompetency).where(ActivityCompetency.activity_id == activity.id)))
            if (activity.level != entry["level"] or len(links) != 1
                    or links[0].competency_id != competencies[entry["competency"]].id
                    or links[0].weight != Decimal("1.0000")):
                raise ValueError(f"Conflicting historical activity associations: {code}")
            read_content(activity)
            historical.append(activity)
    activities = []
    for entry in entries:
        activity = existing.get((entry["code"], entry["version"]))
        values = activity_values(entry)
        if activity is None:
            activity = Activity(id=uuid5(NAMESPACE_URL, f"softskills-lab/activity/{entry['code']}/{entry['version']}"), **values)
            db.add(activity)
            db.flush()
        else:
            ensure_values(activity, values)
        competency_id = competencies[entry["competency"]].id
        links = list(db.scalars(select(ActivityCompetency).where(ActivityCompetency.activity_id == activity.id)))
        if links:
            if len(links) != 1 or links[0].competency_id != competency_id:
                raise ValueError(f"Conflicting competency associations: {activity.code}")
            ensure_values(links[0], {"weight": Decimal("1.0000")})
        else:
            db.add(ActivityCompetency(activity_id=activity.id, competency_id=competency_id, weight=Decimal("1.0000")))
        read_content(activity)
        activities.append(activity)
    # Retain IDs, definitions and attempt hashes; only the latest catalog is offered.
    for activity in historical:
        activity.is_active = False
    db.flush()
    return activities


def main() -> None:
    try:
        with SessionLocal.begin() as db:
            activities = seed_activities(db)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print(f"Official catalog ready: {len(activities)} activities; 24 active; 24 ready; six competencies, four levels")


if __name__ == "__main__":
    main()
