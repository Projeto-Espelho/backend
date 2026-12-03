from datetime import datetime
from uuid import UUID
from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.assessment_flow import AssessmentSessionDetail, AssessmentResultResponse
from app.services import assessment_recovery_service as service

class AssessmentReference(BaseModel):
    id: UUID
    status: str
    started_at: datetime
    completed_at: datetime | None
    result_id: UUID | None

class AssessmentHistory(BaseModel):
    items: list[AssessmentReference]
    total: int
    limit: int
    offset: int

router = APIRouter(prefix="/assessments", tags=["Assessment recovery"])

@router.get("/current", response_model=AssessmentSessionDetail | None, summary="Most recently started unfinished assessment; UUID descending resolves ties")
def current(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.current(db, user.id)

@router.get("/latest-result", response_model=AssessmentResultResponse | None)
def latest(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.latest(db, user.id)

@router.get("/history", response_model=AssessmentHistory)
def history(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.history(db, user.id, limit, offset)
