"""One atomic official seed: nine competencies, assessment 1 and 36 activities."""
import argparse

from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.seed_assessment import seed_assessment
from app.seed_activities import seed_activities


def seed_all(db: Session, *, consolidate_unused: bool = False) -> None:
    seed_assessment(db, consolidate_unused=consolidate_unused)
    seed_activities(db)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consolidate-unused", action="store_true",
                        help="Explicitly replace recognized unused development assessments; refuses any sessions/responses")
    args = parser.parse_args()
    try:
        with SessionLocal.begin() as db:
            seed_all(db, consolidate_unused=args.consolidate_unused)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Official assessment 1 ready: 9 competencies, 27 questions, 108 options, 27 links; "
          "36 activities (1 active, 35 awaiting content)")


if __name__ == "__main__":
    main()
