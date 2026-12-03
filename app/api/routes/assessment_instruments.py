from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.assessment import (
    AssessmentInstrumentCreate,
    AssessmentInstrumentResponse,
)
from app.services.assessment_service import (
    create_new_assessment_instrument,
    find_assessment_instrument_by_id,
    list_assessment_instruments,
)

router = APIRouter(
    prefix="/assessment-instruments",
    tags=["Assessment Instruments"],
)


@router.post(
    "", dependencies=[Depends(require_catalog_operator)],
    response_model=AssessmentInstrumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment_instrument_route(
    data: AssessmentInstrumentCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_new_assessment_instrument(
            db,
            data,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error


@router.get(
    "",
    response_model=list[AssessmentInstrumentResponse],
)
def list_assessment_instruments_route(
    db: Session = Depends(get_db),
):
    return list_assessment_instruments(db)


@router.get(
    "/{instrument_id}",
    response_model=AssessmentInstrumentResponse,
)
def get_assessment_instrument_route(
    instrument_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return find_assessment_instrument_by_id(
            db,
            instrument_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
