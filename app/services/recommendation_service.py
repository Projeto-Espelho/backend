from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import DevelopmentError
from app.models.recommendation import RecommendationRun
from app.models.assessment import AssessmentResult
from app.repositories import activity_repository, progress_repository
from app.repositories import recommendation_repository as repository
from app.repositories.assessment_session_repository import get_result_scores
from app.schemas.activity import ActivityCompetencySummary
from app.schemas.recommendation import RecommendationItemResponse, RecommendationRunResponse
from app.services.activity_service import serialize_activities
from app.services.recommendation_algorithm import get_algorithm
from app.services.assessment_session_service import owned_session


def serialize_run(db: Session, run: RecommendationRun) -> RecommendationRunResponse:
    rows = repository.get_run_items(db, run.id)
    activities = serialize_activities(db, [activity for _, activity, _ in rows])
    return RecommendationRunResponse(
        id=run.id, assessment_result_id=run.assessment_result_id,
        algorithm_version=run.algorithm_version, generated_at=run.generated_at,
        items=[RecommendationItemResponse(
            id=item.id, priority=item.priority, recommendation_score=item.recommendation_score,
            reason=item.reason, competency=ActivityCompetencySummary.model_validate(competency),
            activity=activities[activity.id],
        ) for item, activity, competency in rows],
    )


def require_owned_result(db: Session, result_id: UUID, user_id: UUID, *, lock: bool = False) -> AssessmentResult:
    result = repository.get_owned_result(db, result_id, user_id, lock=lock)
    if result is None:
        raise DevelopmentError("Assessment result not found", 404)
    get_algorithm(result.scoring_version)
    owned_session(db, result.assessment_session_id, user_id)
    return result


def generate_recommendations(db: Session, result_id: UUID, user_id: UUID) -> RecommendationRunResponse:
    result = require_owned_result(db, result_id, user_id, lock=True)
    algorithm = get_algorithm(result.scoring_version)
    run = repository.get_run(db, result_id, algorithm.ALGORITHM_VERSION)
    if run is None:
        scores = get_result_scores(db, result_id)
        candidates = activity_repository.get_recommendation_candidates(
            db, [competency.id for _, competency in scores],
        )
        completed_ids = progress_repository.get_completed_activity_ids(db, user_id)
        items = algorithm.select_recommendations(scores, candidates, completed_ids)
        run = RecommendationRun(assessment_result_id=result_id, algorithm_version=algorithm.ALGORITHM_VERSION)
        try:
            run = repository.create_run(db, run, items)
        except IntegrityError as error:
            # create_run has already rolled back. Covers writers that bypass the row lock.
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint != "uq_recommendation_result_algorithm":
                raise DevelopmentError("Recommendation persistence conflict", 409) from error
            run = repository.get_run(db, result_id, algorithm.ALGORITHM_VERSION)
            if run is None:
                raise DevelopmentError("Recommendation persistence conflict", 409) from error
    return serialize_run(db, run)


def get_recommendations(db: Session, result_id: UUID, user_id: UUID) -> RecommendationRunResponse:
    result = require_owned_result(db, result_id, user_id)
    algorithm = get_algorithm(result.scoring_version)
    run = repository.get_run(db, result_id, algorithm.ALGORITHM_VERSION)
    if run is None:
        raise DevelopmentError("Recommendations not generated for this result", 404)
    return serialize_run(db, run)
