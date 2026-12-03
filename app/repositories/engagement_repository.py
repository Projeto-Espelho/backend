from sqlalchemy import select
from app.models.engagement import LearningPreference,EngagementEvent,LearningGoal,LearningReminder,ExperienceRating,InteractionSession

PREFERENCE_FIELDS=('personalization_enabled','reminders_enabled','reminders_per_week','timezone','quiet_start','quiet_end','goals_enabled','rewards_enabled','social_enabled','public_recognition','public_alias','reduced_stimulation')

def preference(db,user_id,create=False):
    row=db.get(LearningPreference,user_id)
    if row is None:
        row=LearningPreference(user_id=user_id,personalization_enabled=True,reminders_enabled=False,reminders_per_week=3,timezone='America/Sao_Paulo',quiet_start=22,quiet_end=8,goals_enabled=True,rewards_enabled=True,social_enabled=False,public_recognition=False,public_alias=None,reduced_stimulation=False)
        if create:db.add(row);db.flush()
    return row

def owned(db,model,user_id,ident):
    return db.scalar(select(model).where(model.id==ident,model.user_id==user_id))

def for_user(db,model,user_id):
    return list(db.scalars(select(model).where(model.user_id==user_id).order_by(model.created_at,model.id)))

def event(db,user_id,key):
    return db.scalar(select(EngagementEvent).where(EngagementEvent.user_id==user_id,EngagementEvent.dedup_key==key))
