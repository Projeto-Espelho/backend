"""Atomic publication of the official IPIP assessment and complete activity catalog."""
import argparse

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.seed_assessment import seed_assessment
from app.seed_activities import seed_activities
from app.seed_learning import seed_learning


def seed_all(db: Session) -> None:
    seed_assessment(db)
    seed_activities(db)
    seed_learning(db)


def main() -> None:
    # The former --consolidate-unused flag is deliberately no longer supported.
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        with SessionLocal.begin() as db:
            seed_all(db)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Assessment Version 1 ready: 50 questions, 250 options, 5 traits, 50 trait links, 6 soft skills; "
          "official catalog: 24 activities (24 active, 24 ready; one per competency/level); 6 learning paths, 12 practical forms, persuasion policy, achievements and voluntary challenge")


if __name__ == "__main__":
    main()
