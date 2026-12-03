from app.api.dependencies.catalog import require_catalog_operator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.assessment import (
    AssessmentVersionCreate,
    AssessmentVersionResponse,
)
from app.services.assessment_service import (
    create_new_assessment_version,
    find_assessment_version_by_id,
    list_assessment_versions,
)

router = APIRouter(
    prefix="/assessment-versions",
    tags=["Assessment Versions"],
)


@router.post(
    "", dependencies=[Depends(require_catalog_operator)],
    response_model=AssessmentVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment_version_route(
    data: AssessmentVersionCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_new_assessment_version(
            db,
            data,
        )

    except ValueError as error:
        message = str(error)

        if message == "Assessment instrument not found":
            status_code = status.HTTP_404_NOT_FOUND
        else:
            status_code = status.HTTP_409_CONFLICT

        raise HTTPException(
            status_code=status_code,
            detail=message,
        ) from error


@router.get(
    "/instrument/{instrument_id}",
    response_model=list[AssessmentVersionResponse],
)
def list_assessment_versions_route(
    instrument_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return list_assessment_versions(
            db,
            instrument_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error


@router.get(
    "/{version_id}",
    response_model=AssessmentVersionResponse,
)
def get_assessment_version_route(
    version_id: UUID,
    db: Session = Depends(get_db),
):
    try:
        return find_assessment_version_by_id(
            db,
            version_id,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        ) from error
