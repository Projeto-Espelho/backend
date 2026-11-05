from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.assessment_flow import (
    ActiveAssessmentResponse, AssessmentSessionResponse, AssessmentResponsesCreate,
    AssessmentResponsesResponse, AssessmentResultResponse, AssessmentSessionDetail,
)
from app.services import assessment_session_service as service

router = APIRouter(prefix="/assessments", tags=["Assessments"])


@router.get("/active", response_model=ActiveAssessmentResponse)
def active(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return service.get_active_assessment(db)


@router.post("/start", response_model=AssessmentSessionResponse, status_code=status.HTTP_201_CREATED)
def start(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return service.start_assessment(db, current_user.id)


@router.get("/{session_id}", response_model=AssessmentSessionDetail)
def detail(session_id: UUID, db: Session = Depends(get_db),
           current_user: User = Depends(get_current_user)):
    return service.get_session_detail(db, session_id, current_user.id)


@router.post("/{session_id}/responses", response_model=AssessmentResponsesResponse)
def responses(session_id: UUID, data: AssessmentResponsesCreate, db: Session = Depends(get_db),
              current_user: User = Depends(get_current_user)):
    return service.submit_responses(db, session_id, current_user.id, data)


@router.post("/{session_id}/complete", response_model=AssessmentResultResponse)
def complete(session_id: UUID, db: Session = Depends(get_db),
             current_user: User = Depends(get_current_user)):
    return service.complete_assessment(db, session_id, current_user.id)


@router.get("/{session_id}/result", response_model=AssessmentResultResponse)
def result(session_id: UUID, db: Session = Depends(get_db),
           current_user: User = Depends(get_current_user)):
    return service.get_assessment_result(db, session_id, current_user.id)
