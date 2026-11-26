"""Shared conflict checks for transactional domain seeds."""
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.competency import Competency


def ensure_values(record: object, expected: dict) -> None:
    for field, value in expected.items():
        if getattr(record, field) != value:
            raise ValueError(f"Seed conflict: {type(record).__name__}.{field}; existing data was not changed")


def seed_competencies(db: Session, entries: list[dict]) -> dict[str, Competency]:
    """Ensure named soft skills exist without rewriting any historical rows."""
    result = {}
    for entry in entries:
        competency = db.scalar(select(Competency).where(Competency.code == entry["code"]).with_for_update())
        if competency is None:
            competency = Competency(id=uuid5(NAMESPACE_URL, f"softskills-lab/competency/{entry['code']}"), **entry)
            db.add(competency)
            db.flush()
        ensure_values(competency, entry | {"is_active": True})
        result[entry["code"]] = competency
    return result
