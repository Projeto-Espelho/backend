from sqlalchemy import select
from uuid import uuid4
from app.core.errors import DevelopmentError
from app.models.engagement import LearningPreference,ChallengeParticipation
from app.repositories.engagement_repository import preference,PREFERENCE_FIELDS
from app.services.learning_support import transactional,now


def get_preferences(db,user_id):
    p=preference(db,user_id)
    return {k:getattr(p,k) for k in PREFERENCE_FIELDS}


@transactional
def update_preferences(db,user_id,data):
    p=preference(db,user_id,create=True)
    before=get_preferences(db,user_id)
    changes=data.model_dump(exclude_unset=True)
    if any(v is None and k!='public_alias' for k,v in changes.items()):
        raise DevelopmentError('Preference values cannot be null')
    if changes.get('social_enabled') is False:
        changes['public_recognition']=False
        for participation in db.scalars(select(ChallengeParticipation).where(ChallengeParticipation.user_id==user_id,ChallengeParticipation.left_at.is_(None))):
            participation.left_at=now()
    for key,value in changes.items():setattr(p,key,value)
    if p.public_recognition and (not p.social_enabled or not p.public_alias):
        raise DevelopmentError('Public recognition requires social consent and a public alias')
    if p.public_alias and db.scalar(select(LearningPreference.user_id).where(LearningPreference.public_alias==p.public_alias,LearningPreference.user_id!=user_id)):
        raise DevelopmentError('Public alias is already in use',409)
    db.flush()
    from app.services.engagement_service import record_event
    if before==get_preferences(db,user_id):return before
    record_event(db,user_id,'preferences_changed','preferences:'+str(uuid4()),{'changed_fields':sorted(changes),'personalization_enabled':p.personalization_enabled,'rewards_enabled':p.rewards_enabled,'reminders_enabled':p.reminders_enabled,'social_enabled':p.social_enabled})
    return get_preferences(db,user_id)
