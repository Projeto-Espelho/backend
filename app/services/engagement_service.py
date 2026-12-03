"""Server events and bounded activity signals. No inferred learning time from elapsed time."""
from datetime import timedelta
from zoneinfo import ZoneInfo
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.engagement import EngagementEvent,InteractionSession,ExperienceRating,LearningGoal,LearningReminder,UserAchievement,ChallengeParticipation
from app.models.progress import ActivityAttempt
from app.models.learning import LearningJourney,PracticalSession
from app.repositories import engagement_repository as repo
from app.services.learning_support import now,transactional


def record_event(db,user_id,kind,key,context=None,occurred_at=None):
    context=context or {}
    event=repo.event(db,user_id,key)
    if event:
        if event.kind!=kind or event.context!=context:raise DevelopmentError('Event request key conflicts with an existing event',409)
        return event
    event=EngagementEvent(user_id=user_id,kind=kind,dedup_key=key,context=context,occurred_at=occurred_at or now())
    db.add(event);db.flush();return event


def owned_attempt(db,user_id,attempt_id):
    attempt=repo.owned(db,ActivityAttempt,user_id,attempt_id)
    if attempt is None:raise DevelopmentError('Activity attempt not found',404)
    return attempt


def interaction_response(session):
    return {k:getattr(session,k) for k in ('id','attempt_id','last_sequence','last_signal_at','active_seconds','closed_at')}


@transactional
def start_interaction(db,user_id,data):
    if data.attempt_id:owned_attempt(db,user_id,data.attempt_id)
    current=db.scalar(select(InteractionSession).where(InteractionSession.user_id==user_id,InteractionSession.closed_at.is_(None)))
    if current:
        if current.attempt_id==data.attempt_id:return interaction_response(current)
        current.closed_at=now();db.flush()
    current=InteractionSession(user_id=user_id,attempt_id=data.attempt_id,last_sequence=0,active_seconds=0)
    db.add(current);db.flush()
    return interaction_response(current)


@transactional
def signal(db,user_id,session_id,data):
    session=repo.owned(db,InteractionSession,user_id,session_id)
    if session is None:raise DevelopmentError('Interaction session not found',404)
    key=f'interaction:{session.id}:{data.sequence}'
    prior=repo.event(db,user_id,key)
    if prior:
        if prior.context.get('active')!=data.active:raise DevelopmentError('Interaction signal cannot be changed',409)
        return interaction_response(session)
    if session.closed_at or data.sequence<=session.last_sequence:raise DevelopmentError('Interaction session closed or sequence out of order',409)
    instant=now();elapsed=(instant-session.last_signal_at).total_seconds() if session.last_signal_at else None
    # Both bounding signals must be active; gaps above90s contribute zero, never a capped idle duration.
    previous=repo.event(db,user_id,f'interaction:{session.id}:{session.last_sequence}') if session.last_sequence else None
    counted=int(elapsed) if elapsed is not None and 0<=elapsed<=90 and data.active and previous and previous.context.get('active') else 0
    session.active_seconds+=counted;session.last_sequence=data.sequence;session.last_signal_at=instant
    record_event(db,user_id,'interaction_signal',key,{'interaction_id':str(session.id),'active':data.active,'seconds':counted},instant)
    db.flush();return interaction_response(session)


@transactional
def close_interaction(db,user_id,session_id):
    session=repo.owned(db,InteractionSession,user_id,session_id)
    if session is None:raise DevelopmentError('Interaction session not found',404)
    session.closed_at=session.closed_at or now();db.flush();return interaction_response(session)


@transactional
def rate(db,user_id,attempt_id,data):
    attempt=owned_attempt(db,user_id,attempt_id)
    if attempt.status!='completed':raise DevelopmentError('Complete the activity before rating the experience',409)
    row=db.scalar(select(ExperienceRating).where(ExperienceRating.attempt_id==attempt_id))
    if row:
        if any(getattr(row,k)!=v for k,v in data.model_dump().items()):raise DevelopmentError('Experience rating already recorded',409)
    else:
        row=ExperienceRating(user_id=user_id,attempt_id=attempt_id,**data.model_dump());db.add(row);db.flush()
    event=record_event(db,user_id,'experience_rated','rating:'+str(row.id),{'attempt_id':str(attempt_id)})
    return dict(id=event.id,kind=event.kind,occurred_at=event.occurred_at)


def metrics(db,user_id,days=30,start=None,end=None,retention_origin=None):
    from app.services import learning_service,goal_service,practical_service
    from app.models.activity import Activity
    end=end or now();start=start or end-timedelta(days=days)
    tz=ZoneInfo(repo.preference(db,user_id).timezone)
    events=list(db.scalars(select(EngagementEvent).where(EngagementEvent.user_id==user_id,EngagementEvent.occurred_at>=start,EngagementEvent.occurred_at<end)))
    attempts=list(db.execute(select(ActivityAttempt,Activity).join(Activity).where(ActivityAttempt.user_id==user_id)))
    started=[a for a,_ in attempts if start<=a.created_at<end]
    completed=[(a,b) for a,b in attempts if a.status=='completed' and a.completed_at and start<=a.completed_at<end]
    abandoned=[a for a,_ in attempts if a.status=='abandoned' and a.last_accessed_at and start<=a.last_accessed_at<end]
    dates={e.occurred_at.astimezone(tz).date().isoformat() for e in events if e.kind!='interaction_signal' or e.context.get('active')}
    dates|={a.created_at.astimezone(tz).date().isoformat() for a in started}
    dates|={a.completed_at.astimezone(tz).date().isoformat() for a,_ in completed}
    cohort_completed=sum(a.status=='completed' and a.completed_at and a.completed_at<end for a in started)
    cohort_abandoned=sum(a.status=='abandoned' and a.last_accessed_at and a.last_accessed_at<end for a in started)
    paths=learning_service.all_paths(db,user_id)
    goals=goal_service.list_goals(db,user_id)
    ratings=[r for r in repo.for_user(db,ExperienceRating,user_id) if start<=r.created_at<end]
    practical=list(db.scalars(select(PracticalSession).join(LearningJourney).where(LearningJourney.user_id==user_id,PracticalSession.completed_at>=start,PracticalSession.completed_at<end)))
    all_events=list(db.scalars(select(EngagementEvent).where(EngagementEvent.user_id==user_id,EngagementEvent.occurred_at<end).order_by(EngagementEvent.occurred_at)))
    first=min([e.occurred_at for e in all_events]+[a.created_at for a,_ in attempts if a.created_at<end],default=None)
    first=retention_origin or first
    def retention(day):
        if first is None or end<first+timedelta(days=day+1):return None
        target=first.astimezone(tz).date()+timedelta(days=day)
        return any(e.occurred_at.astimezone(tz).date()==target for e in all_events)
    return dict(period_start=start,period_end=end,timezone=str(tz),active_days=len(dates),active_dates=sorted(dates),weekly_frequency=round(len(dates)*7/max(1,(end-start).total_seconds()/86400),2),
        activities_started=len(started),activities_completed=len(completed),activities_abandoned=len(abandoned),distinct_activities_completed=len({b.code for _,b in completed}),
        completion_rate=round(cohort_completed*100/len(started),2) if started else 0,abandonment_rate=round(cohort_abandoned*100/len(started),2) if started else 0,
        journeys_started=sum(p.started_at is not None and start<=p.started_at<end for p in paths),journeys_completed=sum(p.completed_at is not None and start<=p.completed_at<end for p in paths),
        resumptions=sum(e.kind=='activity_resumed' for e in events),goals_accepted=sum(start<=g.created_at<end for g in repo.for_user(db,LearningGoal,user_id)),goals_completed=sum(g['completed_at'] is not None and start<=g['completed_at']<end for g in goals),
        reminders_read=sum(e.kind=='reminder_read' for e in events),reminders_dismissed=sum(e.kind=='reminder_dismissed' for e in events),
        achievements=sum(start<=a.earned_at<end for a in repo.for_user(db,UserAchievement,user_id)),challenge_participations=sum(start<=p.created_at<end for p in repo.for_user(db,ChallengeParticipation,user_id)),
        active_seconds_estimated=sum(e.context.get('seconds',0) for e in events if e.kind=='interaction_signal'),
        elapsed_seconds=sum(max(0,int((min(a.completed_at or (a.last_accessed_at if a.status=='abandoned' else end) or end,end)-max(a.started_at or a.created_at,start)).total_seconds())) for a,_ in attempts if a.created_at<end and (a.completed_at or end)>start),
        experience_ratings=len(ratings),mean_satisfaction=round(sum(r.satisfaction for r in ratings)/len(ratings),2) if ratings else None,
        mean_usefulness=round(sum(r.usefulness for r in ratings)/len(ratings),2) if ratings else None,practical_assessments_completed=len(practical),
        observed_evolution=[practical_service.evolution(db,user_id,p.id) for p in paths],retention_day_7=retention(7),retention_day_30=retention(30))
