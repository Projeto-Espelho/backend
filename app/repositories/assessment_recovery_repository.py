from sqlalchemy import select, func
from app.models.assessment import AssessmentSession, AssessmentResult

def current(db, user_id):
    return db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == user_id, AssessmentSession.status == "in_progress").order_by(AssessmentSession.started_at.desc(), AssessmentSession.id.desc()).limit(1))

def latest(db, user_id):
    return db.scalar(select(AssessmentSession).join(AssessmentResult).where(AssessmentSession.user_id == user_id, AssessmentSession.status == "completed").order_by(AssessmentSession.completed_at.desc(), AssessmentResult.generated_at.desc(), AssessmentResult.id.desc()).limit(1))

def history(db, user_id, limit, offset):
    rows = db.execute(select(AssessmentSession, AssessmentResult.id).outerjoin(AssessmentResult).where(AssessmentSession.user_id == user_id).order_by(AssessmentSession.started_at.desc(), AssessmentSession.id.desc()).limit(limit).offset(offset)).all()
    total = db.scalar(select(func.count()).select_from(AssessmentSession).where(AssessmentSession.user_id == user_id))
    return rows, total
