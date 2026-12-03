from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.db.session import get_db
from app.schemas.question_option import QuestionOptionCreate, QuestionOptionResponse
from app.services import question_option_service as service

router = APIRouter(prefix="/question-options", tags=["Question Options"],
                   dependencies=[Depends(get_current_user)])


@router.post("", dependencies=[Depends(require_catalog_operator)], response_model=QuestionOptionResponse, status_code=status.HTTP_201_CREATED)
def create_question_option_route(data: QuestionOptionCreate, db: Session = Depends(get_db)):
    return service.create_new_question_option(db, data)


@router.get("/question/{question_id}", response_model=list[QuestionOptionResponse])
def list_question_options_route(question_id: UUID, db: Session = Depends(get_db)):
    return service.list_question_options(db, question_id)


@router.get("/{option_id}", response_model=QuestionOptionResponse)
def get_question_option_route(option_id: UUID, db: Session = Depends(get_db)):
    return service.find_question_option(db, option_id)
