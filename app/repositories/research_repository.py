from sqlalchemy import select
from app.models.research import ResearchStudy,ResearchParticipation

def participation(db,user_id,study_id):
    return db.scalar(select(ResearchParticipation).where(ResearchParticipation.user_id==user_id,ResearchParticipation.study_id==study_id))

def studies(db,user_id):
    own=select(ResearchParticipation.study_id).where(ResearchParticipation.user_id==user_id)
    return list(db.scalars(select(ResearchStudy).where(ResearchStudy.is_active.is_(True) | ResearchStudy.id.in_(own)).order_by(ResearchStudy.starts_at,ResearchStudy.id)))
