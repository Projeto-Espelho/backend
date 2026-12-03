from datetime import timedelta
from sqlalchemy import select
from app.models.engagement import AchievementDefinition,UserAchievement
from app.models.activity import Activity,ActivityCompetency
from app.models.progress import ActivityAttempt
from app.repositories.engagement_repository import preference
from app.services.learning_support import now
from app.services import learning_service,goal_service


def synchronize(db,user_id):
    db.flush()
    completed=list(db.execute(select(ActivityAttempt,ActivityCompetency.competency_id).join(Activity,Activity.id==ActivityAttempt.activity_id).join(ActivityCompetency,ActivityCompetency.activity_id==Activity.id).where(ActivityAttempt.user_id==user_id,ActivityAttempt.status=='completed',ActivityAttempt.completed_at.is_not(None))))
    dates={}
    for attempt,competency_id in completed:dates[competency_id]=min(dates.get(competency_id,attempt.completed_at),attempt.completed_at)
    paths=learning_service.all_paths(db,user_id)
    finished=sorted(p.completed_at for p in paths if p.completed_at)
    skills=sorted(dates.values())
    goals=[g for g in goal_service.list_goals(db,user_id) if g['completed_at']]
    weekly_goals=[g for g in goals if g['ends_at']-g['starts_at']<=timedelta(days=7)]
    earned={}
    if completed:earned['first_activity']=min(a.completed_at for a,_ in completed)
    if finished:earned['first_journey']=finished[0]
    if len(skills)>=3:earned['three_competencies']=skills[2]
    if len(skills)>=len(paths) and paths:earned['six_competencies']=skills[len(paths)-1]
    if paths and len(finished)==len(paths):earned['all_journeys']=finished[-1]
    if weekly_goals:earned['weekly_goal']=min(g['completed_at'] for g in weekly_goals)
    existing={a.achievement_id for a in db.scalars(select(UserAchievement).where(UserAchievement.user_id==user_id))}
    from app.services.engagement_service import record_event
    for definition in db.scalars(select(AchievementDefinition)):
        if definition.code in earned and definition.id not in existing:
            achievement=UserAchievement(user_id=user_id,achievement_id=definition.id,earned_at=earned[definition.code]);db.add(achievement);db.flush()
            record_event(db,user_id,'achievement_earned','achievement:'+str(achievement.id),{'code':definition.code},achievement.earned_at)
    for path in paths:
        if path.completed_at and path.journey_id:
            record_event(db,user_id,'journey_completed','journey-complete:'+str(path.journey_id),{'journey_id':str(path.journey_id),'path_id':str(path.id)},path.completed_at)
    for goal in goals:
        record_event(db,user_id,'goal_completed','goal-complete:'+str(goal['id']),{'goal_id':str(goal['id'])},goal['completed_at'])


def list_achievements(db,user_id):
    owned={a.achievement_id:a.earned_at for a in db.scalars(select(UserAchievement).where(UserAchievement.user_id==user_id))}
    enabled=preference(db,user_id).rewards_enabled
    return [dict(id=d.id,code=d.code,title=d.title,description=d.description,earned_at=owned.get(d.id),presentation_enabled=enabled) for d in db.scalars(select(AchievementDefinition).order_by(AchievementDefinition.code))]
