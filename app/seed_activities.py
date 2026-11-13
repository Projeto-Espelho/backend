"""Run `python -m app.seed_activities` after the assessment seed.

Only project content from the compatible historical prototype is imported.
Incomplete activities remain inactive; unrelated competencies are never created.
Existing contents are verified rather than overwritten, following app.seed.
"""
import json
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import SUPPORTED_COMPETENCY_CODES
from app.db.session import SessionLocal
from app.models.activity import Activity, ActivityCompetency
from app.models.competency import Competency
from app.seed import ensure_values

SEED_PATH = Path(__file__).with_name("seed_data") / "activities_v1.json"


def activity_values(entry: dict) -> dict:
    return {key: entry[key] for key in (
        "title", "description", "instructions", "difficulty", "estimated_minutes",
        "activity_type", "is_active",
    )}


def find_or_create_activity(db: Session, entry: dict) -> Activity:
    activity_id = uuid5(NAMESPACE_URL, f"softskills-lab/activity/{entry['key']}")
    matches = list(db.scalars(select(Activity).where(
        (Activity.id == activity_id) | (Activity.title == entry["title"]),
    )).all())
    if len(matches) > 1:
        raise ValueError(f"Ambiguous existing activity: {entry['title']}; review without deleting history")
    values = activity_values(entry)
    if matches:
        activity = matches[0]
        ensure_values(activity, values)
    else:
        activity = Activity(id=activity_id, **values)
        db.add(activity)
        db.flush()
    return activity


def seed_activity_links(
    db: Session, activity: Activity, entries: list[dict], competencies: dict[str, Competency],
) -> None:
    expected: dict = {}
    for entry in entries:
        code = entry["code"]
        if code not in competencies:
            raise ValueError(f"Unsupported activity competency: {code}")
        weight = Decimal(entry["weight"])
        if not weight.is_finite() or weight <= 0 or weight > Decimal("999999.9999"):
            raise ValueError("Activity weight must fit Numeric(10,4) and be positive")
        if weight != weight.quantize(Decimal("0.0001")):
            raise ValueError("Activity weight must have at most four decimal places")
        competency_id = competencies[code].id
        if competency_id in expected:
            raise ValueError("Duplicate activity competency in seed")
        expected[competency_id] = weight
    if not expected:
        raise ValueError("Seed activity requires a supported competency")
    links = {link.competency_id: link for link in db.scalars(select(ActivityCompetency).where(
        ActivityCompetency.activity_id == activity.id,
    ))}
    if links.keys() - expected.keys():
        raise ValueError(f"Unexpected competency associations on activity: {activity.title}")
    for competency_id, weight in expected.items():
        if competency_id in links:
            ensure_values(links[competency_id], {"weight": weight})
        else:
            db.add(ActivityCompetency(activity_id=activity.id, competency_id=competency_id, weight=weight))
    db.flush()


def seed_activities(db: Session) -> list[Activity]:
    data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    # Lock the existing competencies in a stable order to serialize simultaneous seed runs.
    competencies = {competency.code: competency for competency in db.scalars(select(Competency).where(
        Competency.code.in_(SUPPORTED_COMPETENCY_CODES),
    ).order_by(Competency.id).with_for_update())}
    if set(competencies) != set(SUPPORTED_COMPETENCY_CODES):
        raise ValueError("Run python -m app.seed first; the three assessment competencies are required")
    if any(not competency.is_active for competency in competencies.values()):
        raise ValueError("Assessment competencies must be active; no existing state was changed")
    activities = []
    for entry in data["activities"]:
        activity = find_or_create_activity(db, entry)
        seed_activity_links(db, activity, entry["competencies"], competencies)
        activities.append(activity)
    return activities


def main() -> None:
    with SessionLocal.begin() as db:
        activities = seed_activities(db)
        active = sum(activity.is_active for activity in activities)
        total = len(activities)
    print(f"Activities ready: {total} records; {active} active; {total - active} awaiting content")


if __name__ == "__main__":
    main()
