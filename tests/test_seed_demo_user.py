import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.assessment import (
    AssessmentResponse,
    AssessmentResult,
    AssessmentSession,
    QuestionOption,
)
from app.models.personality import AssessmentTraitScore
from app.models.user import User
from app.seed_demo_user import (
    DEMO_ANSWER_VALUES,
    DEMO_USER_EMAIL,
    seed_demo_user,
)


def test_demo_user_seed_completes_and_reuses_assessment(seeded):
    password = "local-demo-password"
    with Session(seeded) as db:
        user, assessment = seed_demo_user(db, password)
        user_id, assessment_id = user.id, assessment.id

        assert user.name == "Teste"
        assert user.email == DEMO_USER_EMAIL
        assert assessment.status == "completed"
        assert db.scalar(
            select(func.count())
            .select_from(AssessmentResponse)
            .where(AssessmentResponse.assessment_session_id == assessment.id)
        ) == 50
        result = db.scalar(
            select(AssessmentResult).where(
                AssessmentResult.assessment_session_id == assessment.id
            )
        )
        assert result is not None
        assert db.scalar(
            select(func.count())
            .select_from(AssessmentTraitScore)
            .where(AssessmentTraitScore.assessment_result_id == result.id)
        ) == 5

        responses = list(
            db.scalars(
                select(AssessmentResponse).where(
                    AssessmentResponse.assessment_session_id == assessment.id
                )
            )
        )
        selected_values = {
            response.question_id: db.get(QuestionOption, response.option_id).value
            for response in responses
        }
        assert len(set(selected_values.values())) > 1
        assert len(DEMO_ANSWER_VALUES) == 5

    with Session(seeded) as db:
        repeated_user, repeated_assessment = seed_demo_user(db, password)
        assert repeated_user.id == user_id
        assert repeated_assessment.id == assessment_id
        assert db.scalar(select(func.count()).select_from(User)) == 1
        assert db.scalar(select(func.count()).select_from(AssessmentSession)) == 1


def test_demo_user_seed_rejects_a_different_existing_password(seeded):
    with Session(seeded) as db:
        seed_demo_user(db, "local-demo-password")

    with Session(seeded) as db:
        with pytest.raises(ValueError, match="does not match"):
            seed_demo_user(db, "different-password")
