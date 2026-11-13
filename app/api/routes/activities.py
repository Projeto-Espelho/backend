from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.schemas.activity import ActivityResponse
from app.services import activity_service as service

router = APIRouter(prefix="/activities", tags=["Activities"],
                   dependencies=[Depends(get_current_user)])


@router.get("", response_model=list[ActivityResponse])
def list_activities(db: Session = Depends(get_db)) -> list[ActivityResponse]:
    return service.list_activities(db)


@router.get("/{activity_id}", response_model=ActivityResponse)
def get_activity(activity_id: UUID, db: Session = Depends(get_db)) -> ActivityResponse:
    return service.find_activity(db, activity_id)
