from datetime import timedelta
from sqlalchemy import select
from zoneinfo import ZoneInfo
from app.core.errors import DevelopmentError
from app.models.engagement import LearningReminder
from app.repositories import engagement_repository as repo
from app.services.learning_support import now,transactional
from app.services import learning_service,practical_service,goal_service


def serialize(row):
    return {k:getattr(row,k) for k in ('id','kind','message','context','available_at','read_at','dismissed_at')}


@transactional
def available(db,user_id):
    prefs=repo.preference(db,user_id);instant=now();local=instant.astimezone(ZoneInfo(prefs.timezone))
    if not prefs.reminders_enabled or prefs.reminders_per_week==0:return []
    quiet=(prefs.quiet_start<=local.hour<prefs.quiet_end) if prefs.quiet_start<prefs.quiet_end else (local.hour>=prefs.quiet_start or local.hour<prefs.quiet_end) if prefs.quiet_start>prefs.quiet_end else False
    if quiet:return []
    recent=list(db.scalars(select(LearningReminder).where(LearningReminder.user_id==user_id,LearningReminder.available_at>instant-timedelta(days=7)).order_by(LearningReminder.available_at.desc())))
    today_key='learning:'+local.date().isoformat()
    exists=any(r.dedup_key==today_key for r in recent)
    if not exists and len(recent)<prefs.reminders_per_week and not any(r.available_at>instant-timedelta(days=1) for r in recent):
        candidate=None
        for path in learning_service.all_paths(db,user_id):
            practical=practical_service.availability(db,user_id,path.id)
            if practical['final_available'] and not practical['final_session_id']:
                candidate=('practical_final','A avaliação prática final está disponível. Você pode registrar o que observou nesta jornada.',{'path_id':str(path.id)});break
        suggestions=learning_service.recommendations(db,user_id).items
        if candidate is None and suggestions:
            item=suggestions[0]
            candidate=('resume' if item.kind=='resume' else 'continue','Quando houver um momento adequado, você pode '+('retomar sua prática em andamento.' if item.kind=='resume' else 'continuar pela próxima atividade disponível.'),{'path_id':str(item.path_id),'activity_id':str(item.activity_id),'attempt_id':str(item.attempt_id) if item.attempt_id else None})
        if candidate is None and prefs.goals_enabled:
            goal=next((g for g in goal_service.list_goals(db,user_id) if g['state']=='active'),None)
            if goal:candidate=('goal','Sua meta está disponível para acompanhamento ou ajuste conforme sua rotina.',{'goal_id':str(goal['id'])})
        if candidate:
            kind,message,context=candidate
            reminder=LearningReminder(user_id=user_id,dedup_key=today_key,kind=kind,message=message,context=context,available_at=instant)
            db.add(reminder);db.flush();recent.insert(0,reminder)
    return [serialize(r) for r in recent if r.dismissed_at is None]


@transactional
def interact(db,user_id,reminder_id,data):
    row=repo.owned(db,LearningReminder,user_id,reminder_id)
    if row is None:raise DevelopmentError('Reminder not found',404)
    if row.available_at>now():raise DevelopmentError('Reminder not available',409)
    field='read_at' if data.action=='read' else 'dismissed_at'
    if getattr(row,field) is None:
        setattr(row,field,now())
        from app.services.engagement_service import record_event
        record_event(db,user_id,'reminder_'+('read' if data.action=='read' else 'dismissed'),f'reminder:{row.id}:{data.action}',{'reminder_id':str(row.id)})
    db.flush();return serialize(row)
