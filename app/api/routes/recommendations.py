from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.progress import ActivityAttemptResponse
from app.schemas.recommendation import RecommendationRunResponse
from app.services import recommendation_service, progress_service

router = APIRouter(tags=["Recommendations"])


@router.post("/assessment-results/{result_id}/recommendations", response_model=RecommendationRunResponse)
def generate_recommendations(
    result_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> RecommendationRunResponse:
    return recommendation_service.generate_recommendations(db, result_id, current_user.id)


@router.get("/assessment-results/{result_id}/recommendations", response_model=RecommendationRunResponse)
def get_recommendations(
    result_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> RecommendationRunResponse:
    return recommendation_service.get_recommendations(db, result_id, current_user.id)


@router.post("/recommendation-items/{item_id}/start", response_model=ActivityAttemptResponse)
def start_activity(
    item_id: UUID, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
) -> ActivityAttemptResponse:
    return progress_service.start_activity(db, item_id, current_user.id)
