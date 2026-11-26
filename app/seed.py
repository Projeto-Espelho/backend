"""Atomic publication of official IPIP assessment and the unchanged activity catalog."""
import argparse

from sqlalchemy.orm import Session

from app.core.development import ACTIVITY_CATALOG_COMPETENCY_CODES
from app.db.session import SessionLocal
from app.seed_assessment import seed_assessment
from app.seed_activities import seed_activities
from app.seed_common import seed_competencies

# Catalog metadata is independent of the competencies produced by the official assessment.
ACTIVITY_COMPETENCY_NAMES = (
    "Criatividade, Originalidade e Iniciativa", "Resolução de Problemas Complexos",
    "Pensamento Crítico e Inovação", "Gestão de Tempo", "Gestão de Estresse",
    "Liderança", "Comunicação", "Motivação", "Assertividade",
)


def seed_all(db: Session) -> None:
    seed_assessment(db)
    seed_competencies(db, [{"code": code, "name": name}
                          for code, name in zip(ACTIVITY_CATALOG_COMPETENCY_CODES, ACTIVITY_COMPETENCY_NAMES)])
    seed_activities(db)


def main() -> None:
    # The former --consolidate-unused flag is deliberately no longer supported.
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        with SessionLocal.begin() as db:
            seed_all(db)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Assessment Version 1 ready: 50 questions, 250 options, 5 traits, 50 trait links, 6 soft skills; "
          "unchanged catalog: 36 activities (1 active, 35 awaiting content)")


if __name__ == "__main__":
    main()
