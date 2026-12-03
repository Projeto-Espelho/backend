from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.errors import AssessmentError

from app.db.session import get_db
from app.schemas.assessment import (
    QuestionCreate,
    QuestionResponse,
)
from app.services.assessment_service import (
    create_new_question,
    find_question_by_id,
    list_questions_by_version,
)

router = APIRouter(
    prefix="/questions",
    tags=["Questions"],
)


@router.post(
    "", dependencies=[Depends(require_catalog_operator)],
    response_model=QuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_question_route(
    data: QuestionCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_new_question(
            db,
            data,
        )

    except AssessmentError:
        raise
    except ValueError as error:
        message = str(error)

        if message == "Assessment version not found":
            status_code = status.HTTP_404_NOT_FOUND
        elif message == "Question code already registered for this assessment version":
            status_code = status.HTTP_409_CONFLICT
        else:
            status_code = status.HTTP_400_BAD_REQUEST

        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from error


@router.get(
    "/version/{version_id}",
    response_model=list[QuestionResponse],
)
def list_questions_by_version_route(
    version_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return list_questions_by_version(
            db,
            version_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


@router.get(
    "/{question_id}",
    response_model=QuestionResponse,
)
def get_question_route(
    question_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return find_question_by_id(
            db,
            question_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
