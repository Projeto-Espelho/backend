from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.competency import (
    CompetencyCreate,
    CompetencyResponse,
)
from app.services.competency_service import (
    create_new_competency,
    find_competency_by_id,
    list_competencies,
)

router = APIRouter(
    prefix="/competencies",
    tags=["Competencies"],
)


@router.post(
    "", dependencies=[Depends(require_catalog_operator)],
    response_model=CompetencyResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_competency_route(
    data: CompetencyCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_new_competency(db, data)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        ) from error


@router.get(
    "",
    response_model=list[CompetencyResponse],
)
def list_competencies_route(
    db: Session = Depends(get_db),
):
    return list_competencies(db)


@router.get(
    "/{competency_id}",
    response_model=CompetencyResponse,
)
def get_competency_route(
    competency_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return find_competency_by_id(
            db,
            competency_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
