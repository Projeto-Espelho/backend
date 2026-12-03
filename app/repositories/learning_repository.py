"""Queries for paths and derived progression; never commit inside domain queries."""
from sqlalchemy import select
from app.models.learning import LearningPath, LearningPathItem, LearningJourney
from app.models.activity import Activity
from app.models.progress import ActivityAttempt
from app.models.assessment import AssessmentResult, AssessmentSession, AssessmentResultScore
from app.core.development import ACTIVE_ATTEMPT_STATUSES


def latest_result(db, user_id):
    return db.scalar(select(AssessmentResult).join(AssessmentSession).where(
        AssessmentSession.user_id == user_id, AssessmentSession.status == "completed",
    ).order_by(AssessmentSession.completed_at.desc(), AssessmentResult.generated_at.desc(), AssessmentResult.id.desc()).limit(1))


def reference_score(db, result_id, competency_id):
    return db.scalar(select(AssessmentResultScore).where(AssessmentResultScore.assessment_result_id == result_id, AssessmentResultScore.competency_id == competency_id))


def paths(db):
    return list(db.scalars(select(LearningPath).where(LearningPath.is_active.is_(True)).order_by(LearningPath.position, LearningPath.id)))


def items(db, path_id):
    return list(db.execute(select(LearningPathItem, Activity).join(Activity, Activity.id == LearningPathItem.activity_id).where(LearningPathItem.path_id == path_id).order_by(LearningPathItem.position, LearningPathItem.id)))


def journey(db, user_id, path_id):
    return db.scalar(select(LearningJourney).where(LearningJourney.user_id == user_id, LearningJourney.path_id == path_id))


def attempts(db, user_id, codes):
    return list(db.execute(select(ActivityAttempt, Activity).join(Activity).where(ActivityAttempt.user_id == user_id, Activity.code.in_(codes)).order_by(ActivityAttempt.created_at, ActivityAttempt.id)))


def active_attempt(db, user_id, codes):
    return db.scalar(select(ActivityAttempt).join(Activity).where(ActivityAttempt.user_id == user_id, Activity.code.in_(codes), ActivityAttempt.status.in_(ACTIVE_ATTEMPT_STATUSES)).order_by(ActivityAttempt.created_at, ActivityAttempt.id).limit(1))


def path_for_activity(db, activity):
    return db.scalar(select(LearningPath).join(LearningPathItem).join(Activity, Activity.id == LearningPathItem.activity_id).where(Activity.code == activity.code, LearningPath.is_active.is_(True)))
