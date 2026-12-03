from datetime import timedelta,datetime,time,timezone
from zoneinfo import ZoneInfo
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.engagement import LearningGoal
from app.repositories import engagement_repository as repo
from app.repositories import learning_repository as paths
from app.services.learning_support import transactional,now


def completions(db,user_id,path_id=None,start=None,end=None):
    from app.models.activity import Activity
    from app.models.progress import ActivityAttempt
    query=select(ActivityAttempt,Activity).join(Activity).where(ActivityAttempt.user_id==user_id,ActivityAttempt.status=='completed',ActivityAttempt.completed_at.is_not(None))
    if start:query=query.where(ActivityAttempt.completed_at>=start)
    if end:query=query.where(ActivityAttempt.completed_at<end)
    if path_id:query=query.where(Activity.code.in_([a.code for _,a in paths.items(db,path_id)]))
    first={}
    for attempt,activity in db.execute(query):
        first[activity.code]=min(first.get(activity.code,attempt.completed_at),attempt.completed_at)
    return sorted(first.values())


def serialize(db,goal,instant=None):
    instant=instant or now()
    dates=completions(db,goal.user_id,goal.path_id,max(goal.starts_at,goal.created_at),min(goal.ends_at,goal.disabled_at) if goal.disabled_at else goal.ends_at)
    completed=dates[goal.target-1] if len(dates)>=goal.target else None
    state='disabled' if goal.disabled_at else 'completed' if completed else 'scheduled' if instant<goal.starts_at else 'expired' if instant>=goal.ends_at else 'active'
    return dict(id=goal.id,path_id=goal.path_id,title=goal.title,target=goal.target,starts_at=goal.starts_at,ends_at=goal.ends_at,timezone=goal.timezone,count=len(dates),progress_percent=min(100,round(len(dates)*100/goal.target,2)),state=state,completed_at=completed)


def list_goals(db,user_id):
    return [serialize(db,g) for g in repo.for_user(db,LearningGoal,user_id)]


def suggestions(db,user_id):
    from app.services.learning_service import recommendations
    prefs=repo.preference(db,user_id)
    if not prefs.goals_enabled:return []
    instant=now().astimezone(ZoneInfo(prefs.timezone))
    end=datetime.combine(instant.date()+timedelta(days=7-instant.weekday()),time.min,tzinfo=ZoneInfo(prefs.timezone))
    from app.services.persuasion_service import profile
    target=profile(db,user_id)['suggested_weekly_target']
    return [dict(path_id=i.path_id,title=f'Concluir {target} atividade(s) da jornada nesta semana',target=target,starts_at=instant,ends_at=end,timezone=prefs.timezone) for i in recommendations(db,user_id).items]


@transactional
def create(db,user_id,data):
    existing=db.scalar(select(LearningGoal).where(LearningGoal.user_id==user_id,LearningGoal.request_key==data.request_key))
    if existing:
        fields=data.model_dump(exclude={'request_key'})
        if any(getattr(existing,k)!=v for k,v in fields.items()):raise DevelopmentError('Goal request key already used with different data',409)
        return serialize(db,existing)
    if not repo.preference(db,user_id).goals_enabled:raise DevelopmentError('Goals are disabled in your preferences',409)
    if data.ends_at<=now():raise DevelopmentError('Goal must end in the future')
    if data.path_id:
        from app.services.learning_service import require_path
        require_path(db,data.path_id)
    goal=LearningGoal(user_id=user_id,**data.model_dump());db.add(goal);db.flush()
    from app.services.engagement_service import record_event
    record_event(db,user_id,'goal_accepted','goal:'+str(goal.id),{'goal_id':str(goal.id)})
    return serialize(db,goal)


@transactional
def update(db,user_id,goal_id,data):
    goal=repo.owned(db,LearningGoal,user_id,goal_id)
    if goal is None:raise DevelopmentError('Learning goal not found',404)
    state=serialize(db,goal)
    if state['completed_at'] and (data.target is not None or data.title is not None):
        raise DevelopmentError('Completed goals cannot be rewritten; create a new goal',409)
    if goal.disabled_at and (data.target is not None or data.title is not None):raise DevelopmentError('Disabled goal cannot be changed',409)
    if data.title is not None:goal.title=data.title
    if data.target is not None:goal.target=data.target
    if data.deactivate and not goal.disabled_at:goal.disabled_at=now()
    db.flush()
    from app.services.achievement_service import synchronize
    synchronize(db,user_id)
    return serialize(db,goal)
