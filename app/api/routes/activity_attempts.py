from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.progress import ActivityAttemptResponse, ActivityHistoryResponse, ActivityProgressUpdate, StepSubmissionResponse
from app.schemas.activity_content import StepSubmission
from app.services import progress_service as service

router = APIRouter(prefix="/activity-attempts", tags=["Activity Attempts"])


@router.get("", response_model=ActivityHistoryResponse)
def get_progress(
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityHistoryResponse:
    return service.get_progress(db, current_user.id)


@router.get("/{attempt_id}", response_model=ActivityAttemptResponse)
def get_attempt(
    attempt_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityAttemptResponse:
    return service.get_attempt(db, attempt_id, current_user.id)


@router.patch("/{attempt_id}/progress", response_model=ActivityAttemptResponse)
def update_progress(
    attempt_id: UUID, data: ActivityProgressUpdate,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityAttemptResponse:
    return service.update_progress(db, attempt_id, current_user.id, data)


@router.post("/{attempt_id}/complete", response_model=ActivityAttemptResponse)
def complete_activity(
    attempt_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityAttemptResponse:
    return service.complete_activity(db, attempt_id, current_user.id)


@router.post("/{attempt_id}/abandon", response_model=ActivityAttemptResponse)
def abandon_activity(
    attempt_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityAttemptResponse:
    return service.abandon_activity(db, attempt_id, current_user.id)


@router.post("/{attempt_id}/steps/{step_id}", response_model=StepSubmissionResponse)
def submit_step(
    attempt_id: UUID, step_id: str, data: StepSubmission,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> StepSubmissionResponse:
    return service.submit_step(db, attempt_id, current_user.id, step_id, data)
