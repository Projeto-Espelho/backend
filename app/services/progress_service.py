from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.development import ACTIVE_ATTEMPT_STATUSES, V2_COMPETENCY_CODES
from app.core.errors import DevelopmentError
from app.models.progress import ActivityAttempt
from app.schemas.activity_content import StepSubmission
from app.services import activity_execution as execution
from app.repositories import activity_repository, competency_repository, recommendation_repository
from app.repositories import progress_repository as repository
from app.schemas.activity import ActivityCompetencySummary
from app.schemas.progress import (
    ActivityAttemptResponse, ActivityHistoryResponse, ActivityProgressUpdate,
    CompetencyProgressResponse, ProgressSummary, StepSubmissionResponse,
)
from app.services.activity_service import serialize_activities


def serialize_history(
    db: Session, user_id: UUID, attempt_id: UUID | None = None,
) -> list[ActivityAttemptResponse]:
    rows = repository.get_history(db, user_id, attempt_id)
    activities = serialize_activities(db, [activity for _, activity, _ in rows], include_content=attempt_id is not None)
    return [ActivityAttemptResponse(
        id=attempt.id, activity_id=attempt.activity_id,
        recommendation_item_id=attempt.recommendation_item_id,
        competency=ActivityCompetencySummary.model_validate(competency) if competency else None,
        status=attempt.status, progress_percent=attempt.progress_percent,
        execution_state=execution.read_state(attempt.execution_state),
        started_at=attempt.started_at, completed_at=attempt.completed_at,
        last_accessed_at=attempt.last_accessed_at,
        created_at=attempt.created_at, updated_at=attempt.updated_at,
        activity=activities[activity.id],
    ) for attempt, activity, competency in rows]


def get_attempt(db: Session, attempt_id: UUID, user_id: UUID) -> ActivityAttemptResponse:
    rows = serialize_history(db, user_id, attempt_id)
    if not rows:
        raise DevelopmentError("Activity attempt not found", 404)
    return rows[0]


def start_activity(db: Session, item_id: UUID, user_id: UUID) -> ActivityAttemptResponse:
    item = recommendation_repository.get_owned_item(db, item_id, user_id)
    if item is None:
        raise DevelopmentError("Recommendation item not found", 404)
    activity = activity_repository.get_activity_by_id(db, item.activity_id)
    if activity is None or not activity.is_active:
        raise DevelopmentError("Activity is no longer active", 409)
    competency = competency_repository.get_competency_by_id(db, item.competency_id)
    link = activity_repository.get_activity_competency(db, item.activity_id, item.competency_id)
    if (competency is None or not competency.is_active
            or competency.code not in V2_COMPETENCY_CODES or link is None):
        raise DevelopmentError("Recommended activity competency is no longer available", 409)
    repository.lock_user_for_start(db, user_id)
    attempt = repository.get_active_attempt(db, user_id, item.activity_id)
    now = datetime.now(timezone.utc)
    if attempt is None:
        algorithm_version = recommendation_repository.get_item_algorithm_version(db, item)
        if algorithm_version not in ("v1", "v2"):
            raise DevelopmentError("Unsupported recommendation algorithm", 409)
        state = execution.initial_state(activity) if algorithm_version == "v2" else {}
        attempt = ActivityAttempt(
            user_id=user_id, activity_id=item.activity_id, recommendation_item_id=item.id,
            status="in_progress", progress_percent=0, started_at=now, execution_state=state,
        )
    elif attempt.status == "not_started":
        attempt.status = "in_progress"
        attempt.started_at = now
    # Keep the original attribution when another item references the same active activity.
    attempt.last_accessed_at = now
    repository.save_attempt(db, attempt)
    return get_attempt(db, attempt.id, user_id)


def require_owned_attempt(db: Session, attempt_id: UUID, user_id: UUID) -> ActivityAttempt:
    attempt = repository.get_owned_attempt(db, attempt_id, user_id, lock=True)
    if attempt is None:
        raise DevelopmentError("Activity attempt not found", 404)
    return attempt


def require_open_attempt(attempt: ActivityAttempt) -> None:
    if attempt.status not in ACTIVE_ATTEMPT_STATUSES:
        raise DevelopmentError("Activity attempt is already closed", 409)


def mark_completed(attempt: ActivityAttempt, now: datetime) -> None:
    require_open_attempt(attempt)
    attempt.status = "completed"
    attempt.progress_percent = 100
    attempt.started_at = attempt.started_at or now
    attempt.completed_at = now
    attempt.last_accessed_at = now


def update_progress(
    db: Session, attempt_id: UUID, user_id: UUID, data: ActivityProgressUpdate,
) -> ActivityAttemptResponse:
    attempt = require_owned_attempt(db, attempt_id, user_id)
    if execution.read_state(attempt.execution_state).mode == "structured":
        raise DevelopmentError("Progress is calculated from completed steps; submit a step instead", 409)
    if data.progress_percent < attempt.progress_percent:
        raise DevelopmentError("Progress cannot decrease", 409)
    if attempt.status == "completed" and data.progress_percent == 100:
        return get_attempt(db, attempt.id, user_id)
    require_open_attempt(attempt)
    now = datetime.now(timezone.utc)
    if data.progress_percent == 100:
        mark_completed(attempt, now)
    else:
        attempt.status = "in_progress"
        attempt.progress_percent = data.progress_percent
        attempt.started_at = attempt.started_at or now
        attempt.last_accessed_at = now
    repository.save_attempt(db, attempt)
    return get_attempt(db, attempt.id, user_id)


def complete_activity(db: Session, attempt_id: UUID, user_id: UUID) -> ActivityAttemptResponse:
    attempt = require_owned_attempt(db, attempt_id, user_id)
    if attempt.status != "completed":
        require_open_attempt(attempt)
        if execution.read_state(attempt.execution_state).mode == "structured":
            activity = activity_repository.get_activity_by_id(db, attempt.activity_id)
            content, state = execution.load_execution(activity, attempt.execution_state)
            if content.completion_mode != "explicit" and not execution.progress(content, state)[1]:
                raise DevelopmentError("Complete all required steps before finishing", 409)
        mark_completed(attempt, datetime.now(timezone.utc))
        repository.save_attempt(db, attempt)
    return get_attempt(db, attempt.id, user_id)


def abandon_activity(db: Session, attempt_id: UUID, user_id: UUID) -> ActivityAttemptResponse:
    attempt = require_owned_attempt(db, attempt_id, user_id)
    if attempt.status != "abandoned":
        require_open_attempt(attempt)
        attempt.status = "abandoned"
        attempt.last_accessed_at = datetime.now(timezone.utc)
        repository.save_attempt(db, attempt)
    return get_attempt(db, attempt.id, user_id)


def get_progress(db: Session, user_id: UUID) -> ActivityHistoryResponse:
    attempts = serialize_history(db, user_id)
    not_started = [attempt for attempt in attempts if attempt.status == "not_started"]
    in_progress = [attempt for attempt in attempts if attempt.status == "in_progress"]
    completed = [attempt for attempt in attempts if attempt.status == "completed"]
    abandoned = [attempt for attempt in attempts if attempt.status == "abandoned"]
    started_count = len(in_progress) + len(completed) + len(abandoned)
    percent = (Decimal(len(completed)) * 100 / started_count).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP,
    ) if started_count else Decimal(0)
    # Count distinct activities, not repetitions, for each current activity association.
    completed_by_competency: dict[UUID, set[UUID]] = {}
    for attempt in completed:
        for association in attempt.activity.competencies:
            completed_by_competency.setdefault(association.competency.id, set()).add(attempt.activity_id)
    competencies = repository.get_supported_competencies(db)
    competencies.sort(key=lambda competency: V2_COMPETENCY_CODES.index(competency.code))
    return ActivityHistoryResponse(
        not_started=not_started, in_progress=in_progress, completed=completed, abandoned=abandoned,
        summary=ProgressSummary(total_started=started_count, total_completed=len(completed),
                                completion_percentage=percent),
        competencies=[CompetencyProgressResponse(
            id=competency.id, code=competency.code, name=competency.name,
            completed_activities=len(completed_by_competency.get(competency.id, set())),
        ) for competency in competencies],
    )


def submit_step(
    db: Session, attempt_id: UUID, user_id: UUID, step_id: str, data: StepSubmission,
) -> StepSubmissionResponse:
    attempt = require_owned_attempt(db, attempt_id, user_id)
    if attempt.status == "abandoned":
        raise DevelopmentError("Abandoned attempts cannot be reopened", 409)
    if execution.read_state(attempt.execution_state).mode != "structured":
        raise DevelopmentError("Legacy attempts use manual progress", 409)
    activity = activity_repository.get_activity_by_id(db, attempt.activity_id)
    content, state = execution.load_execution(activity, attempt.execution_state)
    state, feedback, changed = execution.submit(content, state, step_id, data)
    if changed:
        require_open_attempt(attempt)
        percent, done = execution.progress(content, state)
        if percent < attempt.progress_percent:
            raise DevelopmentError("Progress cannot decrease", 409)
        now = datetime.now(timezone.utc)
        attempt.execution_state = state.model_dump(mode="json")
        attempt.progress_percent = percent
        attempt.started_at = attempt.started_at or now
        attempt.last_accessed_at = now
        attempt.status = "in_progress"
        if done:
            mark_completed(attempt, now)
        repository.save_attempt(db, attempt)
    return StepSubmissionResponse(attempt=get_attempt(db, attempt.id, user_id), step_id=step_id, feedback=feedback)
