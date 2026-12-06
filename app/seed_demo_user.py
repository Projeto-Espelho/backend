"""Create a local demo user with a completed, deterministic IPIP assessment."""
import os
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.db.session import SessionLocal, engine
from app.models.assessment import (
    AssessmentResponse,
    AssessmentSession,
    Question,
    QuestionOption,
)
from app.models.user import User
from app.repositories import assessment_session_repository as repository
from app.services import assessment_session_service as assessment_service

DEMO_USER_NAME = "Teste"
DEMO_USER_EMAIL = "teste@example.com"
DEMO_ANSWER_VALUES = {
    "EXT": (5, 4, 4, 3, 2, 5, 4, 3, 2, 4),
    "AGR": (4, 5, 4, 3, 5, 3, 4, 5, 2, 4),
    "CON": (5, 4, 3, 5, 4, 3, 4, 5, 4, 3),
    "EST": (2, 3, 2, 4, 3, 1, 3, 4, 2, 3),
    "INT": (4, 5, 4, 5, 3, 4, 5, 3, 4, 5),
}


def _answer_options(
    questions: list[Question], options: list[QuestionOption],
) -> dict[UUID, UUID]:
    options_by_question: dict[UUID, dict[int, UUID]] = {}
    for option in options:
        options_by_question.setdefault(option.question_id, {})[option.value] = option.id

    answers: dict[UUID, UUID] = {}
    for question in questions:
        prefix, number = question.code.split("_", maxsplit=1)
        try:
            value = DEMO_ANSWER_VALUES[prefix][int(number) - 1]
            answers[question.id] = options_by_question[question.id][value]
        except (IndexError, KeyError, ValueError) as error:
            raise ValueError(f"Cannot build demo answer for question {question.code}") from error
    return answers


def seed_demo_user(db: Session, password: str) -> tuple[User, AssessmentSession]:
    if not password:
        raise ValueError("Set DEMO_USER_PASSWORD before creating the demo user")

    version = assessment_service.active_version(db)
    assessment_service.questionnaire(db, version)
    questions, options, _ = repository.get_questionnaire(db, version.id)
    answer_options = _answer_options(questions, options)

    user = db.scalar(
        select(User).where(User.email == DEMO_USER_EMAIL).with_for_update()
    )
    if user is None:
        user = User(
            name=DEMO_USER_NAME,
            email=DEMO_USER_EMAIL,
            password_hash=hash_password(password),
        )
        db.add(user)
        db.flush()
    elif user.name != DEMO_USER_NAME or not user.is_active:
        raise ValueError(
            f"{DEMO_USER_EMAIL} is already registered to a different or inactive account"
        )
    elif not verify_password(password, user.password_hash):
        raise ValueError(
            "DEMO_USER_PASSWORD does not match the existing demo account password"
        )

    completed = db.scalar(
        select(AssessmentSession)
        .where(
            AssessmentSession.user_id == user.id,
            AssessmentSession.assessment_version_id == version.id,
            AssessmentSession.status == "completed",
        )
        .order_by(AssessmentSession.completed_at.desc())
        .limit(1)
    )
    if completed is not None:
        responses = repository.get_responses(db, completed.id)
        if len(responses) != 50 or repository.get_result(db, completed.id) is None:
            raise ValueError(
                "The existing demo assessment is incomplete; review it before reseeding"
            )
        assessment_service.get_assessment_result(db, completed.id, user.id)
        return user, completed

    session = db.scalar(
        select(AssessmentSession)
        .where(
            AssessmentSession.user_id == user.id,
            AssessmentSession.assessment_version_id == version.id,
            AssessmentSession.status == "in_progress",
        )
        .order_by(AssessmentSession.started_at.desc())
        .limit(1)
        .with_for_update()
    )
    if session is None:
        session = AssessmentSession(
            user_id=user.id,
            assessment_version_id=version.id,
            status="in_progress",
        )
        db.add(session)
        db.flush()

    existing_responses = repository.get_responses(db, session.id)
    for response in existing_responses:
        if answer_options.get(response.question_id) != response.option_id:
            raise ValueError(
                "The in-progress demo assessment has different answers; "
                "review it before reseeding"
            )

    answered_questions = {response.question_id for response in existing_responses}
    for question_id, option_id in answer_options.items():
        if question_id not in answered_questions:
            db.add(
                AssessmentResponse(
                    assessment_session_id=session.id,
                    question_id=question_id,
                    option_id=option_id,
                )
            )
    db.flush()

    assessment_service.complete_assessment(db, session.id, user.id)
    return user, db.get(AssessmentSession, session.id)


def main() -> None:
    if engine.url.host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("The demo user seed is restricted to a local PostgreSQL database")
    password = os.getenv("DEMO_USER_PASSWORD")
    if not password:
        raise SystemExit("Set DEMO_USER_PASSWORD in your local .env before running this seed")

    try:
        with SessionLocal() as db:
            user, session = seed_demo_user(db, password)
            user_email = user.email
            assessment_status = session.status
    except ValueError as error:
        raise SystemExit(str(error)) from error

    print(
        f"Demo user ready: {user_email}; assessment {assessment_status} "
        "with 50 varied answers and a result"
    )


if __name__ == "__main__":
    main()
