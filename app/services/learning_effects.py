"""Completion effects run before the existing attempt transaction commits."""
from app.services.engagement_service import record_event
from app.services.achievement_service import synchronize


def synchronize_attempt(db,attempt):
    context={'attempt_id':str(attempt.id),'activity_id':str(attempt.activity_id)}
    record_event(db,attempt.user_id,'activity_started','attempt-start:'+str(attempt.id),context,attempt.started_at or attempt.created_at)
    for step in attempt.execution_state.get('completed_steps',[]):
        record_event(db,attempt.user_id,'activity_step_completed',f'attempt-step:{attempt.id}:{step}',{**context,'step_id':step})
    if attempt.status=='completed':
        record_event(db,attempt.user_id,'activity_completed','attempt-complete:'+str(attempt.id),context,attempt.completed_at)
        synchronize(db,attempt.user_id)
    elif attempt.status=='abandoned':
        record_event(db,attempt.user_id,'activity_abandoned','attempt-abandon:'+str(attempt.id),context,attempt.last_accessed_at)
