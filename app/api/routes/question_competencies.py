from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.schemas.question_competency import QuestionCompetencyCreate, QuestionCompetencyResponse
from app.services import question_competency_service as service

router = APIRouter(prefix="/question-competencies", tags=["Question Competencies"],
                   dependencies=[Depends(get_current_user)])


@router.post("", dependencies=[Depends(require_catalog_operator)], response_model=QuestionCompetencyResponse, status_code=status.HTTP_201_CREATED)
def create_question_competency_route(data: QuestionCompetencyCreate, db: Session = Depends(get_db)):
    return service.create_new_question_competency(db, data)


@router.get("/question/{question_id}", response_model=list[QuestionCompetencyResponse])
def list_question_competencies_route(question_id: UUID, db: Session = Depends(get_db)):
    return service.list_question_competencies(db, question_id)
