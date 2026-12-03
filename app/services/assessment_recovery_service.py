from app.repositories import assessment_recovery_repository as repo
from app.services import assessment_session_service as flow

def current(db, user_id):
    session = repo.current(db, user_id)
    return flow.get_session_detail(db, session.id, user_id) if session else None

def latest(db, user_id):
    session = repo.latest(db, user_id)
    return flow.get_assessment_result(db, session.id, user_id) if session else None

def history(db, user_id, limit, offset):
    rows, total = repo.history(db, user_id, limit, offset)
    return {"items": [{"id": s.id, "status": s.status, "started_at": s.started_at, "completed_at": s.completed_at, "result_id": result_id} for s, result_id in rows], "total": total, "limit": limit, "offset": offset}
