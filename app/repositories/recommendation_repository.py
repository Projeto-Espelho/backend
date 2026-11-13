from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.activity import Activity
from app.models.assessment import AssessmentResult, AssessmentSession
from app.models.competency import Competency
from app.models.recommendation import RecommendationRun, RecommendationItem


def get_owned_result(
    db: Session, result_id: UUID, user_id: UUID, *, lock: bool = False,
) -> AssessmentResult | None:
    statement = select(AssessmentResult).join(AssessmentSession).where(
        AssessmentResult.id == result_id, AssessmentSession.user_id == user_id,
        AssessmentSession.status == "completed",
    )
    if lock:
        statement = statement.with_for_update(of=AssessmentResult)
    return db.scalar(statement)


def get_run(db: Session, result_id: UUID, algorithm_version: str) -> RecommendationRun | None:
    return db.scalar(select(RecommendationRun).where(
        RecommendationRun.assessment_result_id == result_id,
        RecommendationRun.algorithm_version == algorithm_version,
    ))


def get_run_items(
    db: Session, run_id: UUID,
) -> list[tuple[RecommendationItem, Activity, Competency]]:
    statement = select(RecommendationItem, Activity, Competency).join(
        Activity, Activity.id == RecommendationItem.activity_id,
    ).join(Competency, Competency.id == RecommendationItem.competency_id).where(
        RecommendationItem.recommendation_run_id == run_id,
    ).order_by(RecommendationItem.priority, RecommendationItem.id)
    return [(item, activity, competency) for item, activity, competency in db.execute(statement)]


def create_run(
    db: Session, run: RecommendationRun, items: list[RecommendationItem],
) -> RecommendationRun:
    # The result row is locked by the caller; run and items share one transaction.
    try:
        db.add(run)
        db.flush()
        for item in items:
            item.recommendation_run_id = run.id
            db.add(item)
        db.commit()
        db.refresh(run)
        return run
    except Exception:
        db.rollback()
        raise


def get_owned_item(
    db: Session, item_id: UUID, user_id: UUID,
) -> RecommendationItem | None:
    return db.scalar(select(RecommendationItem).join(RecommendationRun).join(
        AssessmentResult,
    ).join(AssessmentSession).where(
        RecommendationItem.id == item_id, AssessmentSession.user_id == user_id,
        AssessmentSession.status == "completed",
    ))


def get_item_algorithm_version(db: Session, item: RecommendationItem) -> str:
    return db.scalars(select(RecommendationRun.algorithm_version).where(
        RecommendationRun.id == item.recommendation_run_id,
    )).one()
