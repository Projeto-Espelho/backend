from datetime import datetime,time,timedelta,timezone
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.engagement import LearningChallenge,ChallengeParticipation,LearningPreference
from app.repositories import engagement_repository as repo
from app.services.learning_support import now,transactional
from app.services.goal_service import completions


def week(instant):
    date=instant.astimezone(timezone.utc).date()
    start=datetime.combine(date-timedelta(days=date.weekday()),time.min,tzinfo=timezone.utc)
    return start,start+timedelta(days=7)


def require_challenge(db,challenge_id):
    challenge=db.get(LearningChallenge,challenge_id)
    if challenge is None or not challenge.is_active:raise DevelopmentError('Challenge not found',404)
    return challenge


def detail(db,user_id,challenge_id):
    challenge=require_challenge(db,challenge_id);start,end=week(now())
    rows=list(db.scalars(select(ChallengeParticipation).where(ChallengeParticipation.challenge_id==challenge_id,ChallengeParticipation.period_start==start)))
    own=next((p for p in rows if p.user_id==user_id),None)
    prefs=repo.preference(db,user_id)
    count=0;people=0;recognition=[];my_count=0
    for p in rows:
        if p.left_at is not None:continue
        settings=repo.preference(db,p.user_id)
        if not settings.social_enabled:continue
        contribution=len(completions(db,p.user_id,challenge.path_id,max(start,p.created_at),min(end,now())))
        count+=contribution;people+=1
        if p.user_id==user_id:my_count=contribution
        if settings.public_recognition and settings.public_alias and own and not own.left_at and prefs.social_enabled:
            recognition.append({'alias':settings.public_alias,'contributions':contribution})
    recognition.sort(key=lambda r:(-r['contributions'],r['alias']))
    return dict(id=challenge.id,code=challenge.code,title=challenge.title,description=challenge.description,target=challenge.target,
        period_start=start,period_end=end,participants=people,collective_count=count,completed=count>=challenge.target,
        joined=own is not None and own.left_at is None,left=own is not None and own.left_at is not None,
        my_contribution=my_count,social_enabled=prefs.social_enabled,recognition=recognition)


def catalog(db,user_id):
    return [detail(db,user_id,c.id) for c in db.scalars(select(LearningChallenge).where(LearningChallenge.is_active.is_(True)).order_by(LearningChallenge.code))]


@transactional
def join(db,user_id,challenge_id,data):
    challenge=require_challenge(db,challenge_id)
    if not data.consent or not repo.preference(db,user_id).social_enabled:
        raise DevelopmentError('Explicit social preference and challenge consent are required',409)
    start,end=week(now())
    row=db.scalar(select(ChallengeParticipation).where(ChallengeParticipation.user_id==user_id,ChallengeParticipation.challenge_id==challenge_id,ChallengeParticipation.period_start==start))
    if row and row.left_at:raise DevelopmentError('Participation ended for this period; you may join the next period',409)
    if row is None:
        row=ChallengeParticipation(user_id=user_id,challenge_id=challenge_id,period_start=start,period_end=end);db.add(row);db.flush()
        from app.services.engagement_service import record_event
        record_event(db,user_id,'challenge_joined','challenge-join:'+str(row.id),{'challenge_id':str(challenge_id)})
    return detail(db,user_id,challenge_id)


@transactional
def leave(db,user_id,challenge_id):
    require_challenge(db,challenge_id);start,_=week(now())
    row=db.scalar(select(ChallengeParticipation).where(ChallengeParticipation.user_id==user_id,ChallengeParticipation.challenge_id==challenge_id,ChallengeParticipation.period_start==start))
    if row and row.left_at is None:
        row.left_at=now();db.flush()
        from app.services.engagement_service import record_event
        record_event(db,user_id,'challenge_left','challenge-leave:'+str(row.id),{'challenge_id':str(challenge_id)})
    return detail(db,user_id,challenge_id)
