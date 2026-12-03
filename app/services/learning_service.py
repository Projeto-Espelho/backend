"""Frozen entry point, actual completions and sequential access to learning paths."""
from uuid import UUID
from app.core.errors import DevelopmentError
from app.models.learning import LearningPath, LearningJourney
from app.repositories import learning_repository as repo
from app.services.assessment_levels import score_level
from app.services.activity_execution import is_ready
from app.services.learning_support import transactional
from app.schemas.learning import PathProgress, PathActivity, LearningRecommendations, LearningSuggestion


def require_path(db, path_id):
    path = db.get(LearningPath, path_id)
    if path is None or not path.is_active:
        raise DevelopmentError("Learning path not found", 404)
    return path


def reference(db, user_id, path, journey):
    result_id = journey.reference_result_id if journey else getattr(repo.latest_result(db, user_id), "id", None)
    score = repo.reference_score(db, result_id, path.competency_id) if result_id else None
    if result_id and score is None:
        raise DevelopmentError("Reference assessment is missing the path competency", 409)
    return result_id, score


def progress(db, user_id, path_id):
    path = require_path(db, path_id)
    journey = repo.journey(db, user_id, path_id)
    rows = repo.items(db, path_id)
    result_id, score = reference(db, user_id, path, journey)
    level = journey.entry_level if journey else score_level(score.normalized_score)[1] if score else None
    entry = journey.entry_position if journey else next((i.position for i, a in rows if a.level == level), None)
    required = set(journey.required_item_ids) if journey else {str(i.id) for i, _ in rows if entry is not None and i.position >= entry}
    history = repo.attempts(db, user_id, [a.code for _, a in rows])
    first, active = {}, {}
    for attempt, activity in history:
        if attempt.status == "completed" and attempt.completed_at:
            first[activity.code] = min(first.get(activity.code, attempt.completed_at), attempt.completed_at)
        if attempt.status in ("in_progress", "not_started"):
            active.setdefault(activity.code, attempt)
    items, blocked, next_id = [], False, None
    for item, activity in rows:
        required_item = str(item.id) in required
        completed = activity.code in first
        available = score is not None and (not required_item or not blocked or completed or activity.code in active)
        if required_item and not completed:
            if not blocked:
                next_id = activity.id
            blocked = True
        ready = activity.is_active and is_ready(activity)
        state = "completed" if completed else "in_progress" if activity.code in active else "unavailable" if not ready else "available" if available else "locked"
        items.append(PathActivity(item_id=item.id, activity_id=activity.id, code=activity.code, version=activity.version,
            title=activity.title, level=activity.level, position=item.position, estimated_minutes=activity.estimated_minutes,
            activity_type=activity.activity_type, required=required_item, available=available and ready,
            state=state, first_completed_at=first.get(activity.code), active_attempt_id=getattr(active.get(activity.code), "id", None)))
    mandatory = [i for i in items if i.required]
    done = [i for i in mandatory if i.first_completed_at]
    complete = bool(mandatory) and len(done) == len(mandatory)
    interactions = [a.last_accessed_at or a.started_at or a.created_at for a, _ in history]
    return PathProgress(id=path.id, code=path.code, name=path.name, description=path.description, objective=path.objective,
        competency_id=path.competency_id, position=path.position, is_active=path.is_active,
        journey_id=getattr(journey, "id", None), reference_result_id=result_id,
        reference_score=float(score.normalized_score) if score else None, entry_level=level, entry_position=entry,
        state="completed" if journey and complete else "in_progress" if journey else "not_started", assessment_required=score is None,
        journey_progress=round(len(done) * 100 / len(mandatory), 2) if mandatory else 0,
        catalog_coverage=round(sum(i.first_completed_at is not None for i in items) * 100 / len(items), 2) if items else 0,
        started_at=getattr(journey, "created_at", None), last_interaction_at=max(interactions) if interactions else None,
        completed_at=max(i.first_completed_at for i in done) if journey and complete else None,
        next_activity_id=None if complete else next_id, activities=items)


def all_paths(db, user_id):
    return [progress(db, user_id, path.id) for path in repo.paths(db)]


def ensure_journey(db, user_id, path_id):
    path = require_path(db, path_id)
    journey = repo.journey(db, user_id, path_id)
    if journey:
        return journey
    state = progress(db, user_id, path_id)
    if state.assessment_required:
        raise DevelopmentError("Complete an IPIP assessment before starting a learning path", 409)
    if state.entry_position is None:
        raise DevelopmentError("Learning path has no entry activity for this level", 409)
    journey = LearningJourney(user_id=user_id, path_id=path.id, reference_result_id=state.reference_result_id,
        entry_level=state.entry_level, entry_position=state.entry_position,
        required_item_ids=[str(i.item_id) for i in state.activities if i.required])
    db.add(journey)
    db.flush()
    from app.services.engagement_service import record_event
    record_event(db, user_id, "journey_started", "journey-start:" + str(journey.id), {"journey_id": str(journey.id), "path_id": str(path.id)}, journey.created_at)
    from app.services.achievement_service import synchronize
    synchronize(db, user_id)
    return journey


@transactional
def start(db, user_id, path_id):
    ensure_journey(db, user_id, path_id)
    return progress(db, user_id, path_id)


def guard_start(db, user_id, activity):
    path = repo.path_for_activity(db, activity)
    if path is None:
        raise DevelopmentError("Activity is not available in a learning path", 409)
    ensure_journey(db, user_id, path.id)
    item = next((i for i in progress(db, user_id, path.id).activities if i.activity_id == activity.id), None)
    if item is None or not item.available:
        raise DevelopmentError("Activity is locked or unavailable in this learning journey", 409)


def recommendations(db, user_id):
    paths = all_paths(db, user_id)
    if not paths or all(p.assessment_required for p in paths):
        return LearningRecommendations(state="assessment_required", items=[], review_available=False)
    selected = []
    for path in sorted(paths, key=lambda p: (p.reference_score if p.reference_score is not None else 101, p.position)):
        if path.journey_progress == 100 or path.assessment_required:
            continue
        candidates = [a for a in path.activities if a.required and not a.first_completed_at and a.available]
        candidate = next((a for a in candidates if a.active_attempt_id), None)
        candidate = candidate or next((a for a in candidates if a.activity_id == path.next_activity_id), None)
        if candidate:
            kind = "resume" if candidate.active_attempt_id else "start" if path.journey_id is None else "continue"
            selected.append(LearningSuggestion(path_id=path.id, competency_id=path.competency_id,
                reference_result_id=path.reference_result_id, activity_id=candidate.activity_id,
                attempt_id=candidate.active_attempt_id, title=candidate.title, level=candidate.level,
                priority=len(selected)+1, kind=kind,
                reason=f"{path.name}: referência {path.reference_score:g}%; nível {candidate.level}. " +
                       {"resume":"Retome a atividade obrigatória em andamento.", "start":"Inicie no ponto de entrada indicado pela avaliação.", "continue":"Continue pela próxima posição obrigatória disponível."}[kind]))
        if len(selected) == 3:
            break
    finished = all(p.journey_progress == 100 for p in paths)
    return LearningRecommendations(state="available" if selected else "completed" if finished else "catalog_unavailable",
        items=selected, review_available=any(a.first_completed_at for p in paths for a in p.activities))
