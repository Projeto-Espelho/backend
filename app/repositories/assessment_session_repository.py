from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.assessment import (
    AssessmentInstrument, AssessmentVersion, Question, QuestionOption,
    QuestionCompetency, AssessmentSession, AssessmentResponse,
    AssessmentResult, AssessmentResultScore,
)
from app.models.competency import Competency
from app.models.personality import PersonalityTrait, QuestionTrait, AssessmentTraitScore
from app.core.development import OFFICIAL_ASSESSMENT_VERSION


def get_active_version(db: Session) -> AssessmentVersion | None:
    return db.scalar(select(AssessmentVersion).join(AssessmentInstrument).where(
        AssessmentInstrument.is_active.is_(True),
        AssessmentVersion.status == "published",
        AssessmentVersion.version == OFFICIAL_ASSESSMENT_VERSION,
    ).order_by(
        AssessmentVersion.published_at.desc().nulls_last(),
        AssessmentVersion.version.desc(), AssessmentVersion.id,
    ).limit(1))


def get_questionnaire(db: Session, version_id: UUID) -> tuple[
    list[Question], list[QuestionOption], list[QuestionCompetency] | list[QuestionTrait],
]:
    questions = list(db.scalars(select(Question).where(
        Question.assessment_version_id == version_id,
    ).order_by(Question.sort_order, Question.code)).all())
    ids = [q.id for q in questions]
    options = list(db.scalars(select(QuestionOption).where(
        QuestionOption.question_id.in_(ids),
    ).order_by(QuestionOption.sort_order, QuestionOption.id)).all())
    version = db.get(AssessmentVersion, version_id)
    link_model = QuestionTrait if version is not None and version.version == 2 else QuestionCompetency
    links = list(db.scalars(select(link_model).where(
        link_model.question_id.in_(ids),
    )).all())
    return questions, options, links


def create_session(db: Session, user_id: UUID, version_id: UUID) -> AssessmentSession:
    session = AssessmentSession(user_id=user_id, assessment_version_id=version_id,
                                status="in_progress")
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session(db: Session, session_id: UUID, *, lock: bool = False) -> AssessmentSession | None:
    statement = select(AssessmentSession).where(AssessmentSession.id == session_id)
    if lock:
        statement = statement.with_for_update()
    return db.scalar(statement)


def get_responses(db: Session, session_id: UUID) -> list[AssessmentResponse]:
    return list(db.scalars(select(AssessmentResponse).where(
        AssessmentResponse.assessment_session_id == session_id,
    ).order_by(AssessmentResponse.question_id)).all())


def save_responses(db: Session, session_id: UUID, answers: dict[UUID, UUID]) -> None:
    # The caller holds the parent session row lock until this transaction commits.
    existing = {r.question_id: r for r in get_responses(db, session_id)}
    now = datetime.now(timezone.utc)
    try:
        for question_id, option_id in answers.items():
            response = existing.get(question_id)
            if response is None:
                response = AssessmentResponse(assessment_session_id=session_id,
                                              question_id=question_id)
                db.add(response)
            response.option_id = option_id
            response.answered_at = now
        db.commit()
    except Exception:
        db.rollback()
        raise


def get_result(db: Session, session_id: UUID) -> AssessmentResult | None:
    return db.scalar(select(AssessmentResult).where(
        AssessmentResult.assessment_session_id == session_id,
    ))


def get_result_scores(db: Session, result_id: UUID) -> list[tuple[AssessmentResultScore, Competency]]:
    return list(db.execute(select(AssessmentResultScore, Competency).join(Competency).where(
        AssessmentResultScore.assessment_result_id == result_id,
    ).order_by(Competency.name)).all())


def get_trait_scores(db: Session, result_id: UUID) -> list[tuple[AssessmentTraitScore, PersonalityTrait]]:
    return list(db.execute(select(AssessmentTraitScore, PersonalityTrait).join(PersonalityTrait).where(
        AssessmentTraitScore.assessment_result_id == result_id,
    ).order_by(PersonalityTrait.sort_order)).all())


def complete_session(
    db: Session, session: AssessmentSession, scores: list[AssessmentResultScore],
    scoring_version: str, trait_scores: list[AssessmentTraitScore],
) -> AssessmentResult:
    # Caller commits after validating the serialized result; no partial completion.
    try:
        result = AssessmentResult(assessment_session_id=session.id, scoring_version=scoring_version)
        db.add(result)
        db.flush()
        for score in [*scores, *trait_scores]:
            score.assessment_result_id = result.id
            db.add(score)
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        db.flush()
        return result
    except Exception:
        db.rollback()
        raise
