from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.api.dependencies.auth import get_current_user
from app.models.user import User
from app.services import learning_service, progress_service
from app.schemas.learning import PathProgress, LearningRecommendations
from app.schemas.progress import ActivityAttemptResponse

router = APIRouter(tags=["Learning paths"])

@router.get("/learning-paths", response_model=list[PathProgress], summary="Six paths with entry, unlocks, journey progress and catalog coverage")
def paths(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return learning_service.all_paths(db, user.id)

@router.get("/learning-paths/{path_id}", response_model=PathProgress)
@router.get("/learning-paths/{path_id}/progress", response_model=PathProgress)
def path(path_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return learning_service.progress(db, user.id, path_id)

@router.post("/learning-paths/{path_id}/start", response_model=PathProgress, summary="Idempotently freeze the reference assessment and required journey")
def start(path_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return learning_service.start(db, user.id, path_id)

@router.post("/learning-paths/{path_id}/activities/{activity_id}/start", response_model=ActivityAttemptResponse)
def activity(path_id: UUID, activity_id: UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return progress_service.start_path_activity(db, user.id, path_id, activity_id)

@router.get("/learning-recommendations", response_model=LearningRecommendations, summary="Up to three unlocked next activities, separate from immutable initial runs")
def recommendations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return learning_service.recommendations(db, user.id)
