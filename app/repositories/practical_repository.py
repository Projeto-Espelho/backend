from sqlalchemy import select
from app.models.learning import PracticalSession, PracticalForm, LearningJourney

def sessions(db, journey_id):
    return {s.phase:s for s in db.scalars(select(PracticalSession).where(PracticalSession.journey_id==journey_id))}

def form(db, competency_id, phase, version=None):
    stmt=select(PracticalForm).where(PracticalForm.competency_id==competency_id, PracticalForm.phase==phase)
    stmt=stmt.where(PracticalForm.version==version) if version else stmt.where(PracticalForm.is_active.is_(True))
    return db.scalar(stmt.order_by(PracticalForm.version.desc()).limit(1))

def owned(db, user_id, session_id):
    return db.scalar(select(PracticalSession).join(LearningJourney).where(PracticalSession.id==session_id,LearningJourney.user_id==user_id))
