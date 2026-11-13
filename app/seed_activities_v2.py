"""Import the official metadata without fabricating missing educational content."""
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.development import V2_COMPETENCY_CODES
from app.db.session import SessionLocal
from app.models.activity import Activity, ActivityCompetency
from app.models.competency import Competency
from app.schemas.activity_content import ActivityContent
from app.seed import ensure_values
from app.seed_activities import activity_values, seed_activity_links
from app.services.activity_execution import read_content

SEED_PATH = Path(__file__).with_name("seed_data") / "activities_v2.json"


def seed_activities_v2(db: Session) -> list[Activity]:
    entries = json.loads(SEED_PATH.read_text(encoding="utf-8"))["activities"]
    expected = Counter({(code, level): 1 for code in V2_COMPETENCY_CODES for level in range(1, 5)})
    if (Counter((entry["competency"], entry["level"]) for entry in entries) != expected
            or len({(entry["code"], entry["version"]) for entry in entries}) != 36):
        raise ValueError("V2 catalog requires 36 unique activities, one per competency/level")
    competencies = {c.code: c for c in db.scalars(select(Competency).where(
        Competency.code.in_(V2_COMPETENCY_CODES),
    ).order_by(Competency.id).with_for_update())}
    if set(competencies) != set(V2_COMPETENCY_CODES) or any(not c.is_active for c in competencies.values()):
        raise ValueError("Run app.seed_assessment_v2 first; nine active competencies are required")
    activities = []
    for entry in entries:
        content = ActivityContent.model_validate(entry["content"]).model_dump(mode="json")
        if entry["is_active"] != (content["status"] == "ready") or Decimal(entry["weight"]) != 1:
            raise ValueError("Official activities require unit weight and incomplete content must stay inactive")
        metadata = {key: entry[key] for key in ("code", "version", "level")}
        metadata["content"] = content
        activity = db.scalar(select(Activity).where(Activity.code == entry["code"], Activity.version == entry["version"]))
        if "legacy_key" in entry:
            legacy_id = uuid5(NAMESPACE_URL, f"softskills-lab/activity/{entry['legacy_key']}")
            matches = list(db.scalars(select(Activity).where(
                (Activity.id == legacy_id) | (Activity.title == entry["title"]),
            )))
            if len(matches) > 1 or (matches and activity is not None and matches[0].id != activity.id):
                raise ValueError(f"Ambiguous legacy mapping for {entry['title']}; review without deleting history")
            if activity is None and matches:
                activity = matches[0]
                if any(getattr(activity, field) is not None for field in metadata):
                    raise ValueError(f"Existing activity has conflicting V2 metadata: {entry['title']}")
                # Verify all original presentation fields before enriching only V2 fields/type.
                original = activity_values(entry)
                original.pop("activity_type")
                ensure_values(activity, original)
                if activity.activity_type not in (None, entry["activity_type"]):
                    raise ValueError(f"Conflicting legacy interaction type: {entry['title']}")
                for field, value in metadata.items():
                    setattr(activity, field, value)
                activity.activity_type = entry["activity_type"]
        else:
            legacy_id = uuid5(NAMESPACE_URL, f"softskills-lab/activity/{entry['code']}/{entry['version']}")
        values = activity_values(entry) | metadata
        if activity is None:
            activity = Activity(id=legacy_id, **values)
            db.add(activity)
            db.flush()
        else:
            ensure_values(activity, values)
        seed_activity_links(db, activity, [{"code": entry["competency"], "weight": entry["weight"]}], competencies)
        if activity.is_active:
            read_content(activity)
        activities.append(activity)
    db.flush()
    return activities


def main() -> None:
    with SessionLocal.begin() as db:
        activities = seed_activities_v2(db)
        active = sum(activity.is_active for activity in activities)
    print(f"V2 catalog ready: {len(activities)} records; {active} active; {len(activities) - active} awaiting content")


if __name__ == "__main__":
    main()
