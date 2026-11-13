from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AssessmentError
from app.core.development import V2_COMPETENCY_CODES
from app.models.assessment import AssessmentSession, AssessmentVersion
from app.repositories import assessment_repository as catalog
from app.repositories import assessment_session_repository as repository
from app.schemas.assessment_flow import (
    ActiveAssessmentResponse, AssessmentAnswerCreate, AssessmentOptionResponse,
    AssessmentQuestionResponse, AssessmentResponsesCreate, AssessmentResponsesResponse,
    AssessmentResultResponse, AssessmentScoreResponse, AssessmentSessionDetail,
    AssessmentSessionResponse,
)
from app.services.assessment_scoring import COMPETENCY_ORDER, calculate_scores, LEVELS
from app.services.assessment_versioning import resolve_scoring_version, validate_v2_questionnaire


def active_version(db: Session) -> AssessmentVersion:
    version = repository.get_active_version(db)
    if version is None:
        raise AssessmentError("No published assessment available", 404)
    return version


def questionnaire(db: Session, version: AssessmentVersion) -> ActiveAssessmentResponse:
    instrument = catalog.get_assessment_instrument_by_id(db, version.instrument_id)
    questions, options, links = repository.get_questionnaire(db, version.id)
    if resolve_scoring_version(version) == "v2":
        validate_v2_questionnaire(db, questions, options, links)
    for question in questions:
        values = {option.value for option in options if option.question_id == question.id}
        if len(values) < 2:
            raise AssessmentError("Assessment question requires a non-constant scoring scale", 409)
        associations = [link for link in links if link.question_id == question.id]
        if not associations:
            raise AssessmentError("Assessment question has no competencies", 409)
        if any(not link.weight.is_finite() or link.weight <= 0 for link in associations):
            raise AssessmentError("Assessment competency weight must be positive", 409)
    if not questions:
        raise AssessmentError("Assessment has no active questions", 409)
    return ActiveAssessmentResponse(
        id=version.id, instrument_id=instrument.id,
        title=version.title or instrument.name, version=version.version,
        questions=[AssessmentQuestionResponse(
            id=question.id, code=question.code, text=question.text,
            sort_order=question.sort_order, is_required=question.is_required,
            options=[AssessmentOptionResponse(id=option.id, text=option.label,
                                             sort_order=option.sort_order)
                     for option in options if option.question_id == question.id],
        ) for question in questions],
    )


def get_active_assessment(db: Session) -> ActiveAssessmentResponse:
    return questionnaire(db, active_version(db))


def start_assessment(db: Session, user_id: UUID) -> AssessmentSession:
    version = active_version(db)
    questionnaire(db, version)
    return repository.create_session(db, user_id, version.id)


def owned_session(
    db: Session, session_id: UUID, user_id: UUID, *, editing: bool = False,
) -> AssessmentSession:
    session = repository.get_session(db, session_id, lock=editing)
    # Deliberately do not reveal another user's session existence.
    if session is None or session.user_id != user_id:
        raise AssessmentError("Assessment session not found", 404)
    if editing and session.status != "in_progress":
        raise AssessmentError("Assessment session is not in progress", 409)
    return session


def get_session_detail(db: Session, session_id: UUID, user_id: UUID) -> AssessmentSessionDetail:
    session = owned_session(db, session_id, user_id)
    version = catalog.get_assessment_version_by_id(db, session.assessment_version_id)
    return AssessmentSessionDetail(
        **AssessmentSessionResponse.model_validate(session).model_dump(),
        assessment=questionnaire(db, version),
        responses=[AssessmentAnswerCreate(question_id=r.question_id, option_id=r.option_id)
                   for r in repository.get_responses(db, session_id)],
    )


def submit_responses(
    db: Session, session_id: UUID, user_id: UUID, data: AssessmentResponsesCreate,
) -> AssessmentResponsesResponse:
    session = owned_session(db, session_id, user_id, editing=True)
    questions, options, _ = repository.get_questionnaire(db, session.assessment_version_id)
    question_ids = {question.id for question in questions}
    option_questions = {option.id: option.question_id for option in options}
    answers = {}
    for response in data.responses:
        if response.question_id in answers:
            raise AssessmentError("Duplicate question in responses")
        if response.question_id not in question_ids:
            raise AssessmentError("Question does not belong to this assessment version")
        if option_questions.get(response.option_id) != response.question_id:
            raise AssessmentError("Option does not belong to question")
        answers[response.question_id] = response.option_id
    repository.save_responses(db, session_id, answers)
    return AssessmentResponsesResponse(
        session_id=session_id,
        responses=[AssessmentAnswerCreate(question_id=r.question_id, option_id=r.option_id)
                   for r in repository.get_responses(db, session_id)],
    )


def get_assessment_result(db: Session, session_id: UUID, user_id: UUID) -> AssessmentResultResponse:
    session = owned_session(db, session_id, user_id)
    result = repository.get_result(db, session_id)
    if session.status != "completed" or result is None:
        raise AssessmentError("Assessment result not found", 404)
    level_numbers = {label: number for _, label, number in LEVELS}
    scores = [AssessmentScoreResponse(
        competency_id=competency.id, code=competency.code, name=competency.name,
        raw_score=score.raw_score, normalized_score=score.normalized_score,
        level=score.level, level_number=level_numbers[score.level],
    ) for score, competency in repository.get_result_scores(db, result.id)]
    order = {code: index for index, code in enumerate(V2_COMPETENCY_CODES)} if result.scoring_version == "v2" else COMPETENCY_ORDER
    scores.sort(key=lambda score: (order.get(score.code, len(order)), score.code))
    return AssessmentResultResponse(
        id=result.id, assessment_id=session.id, completed_at=session.completed_at,
        scoring_version=result.scoring_version, scores=scores,
        focus_competency_id=min(scores, key=lambda score: score.normalized_score).competency_id,
    )


def complete_assessment(db: Session, session_id: UUID, user_id: UUID) -> AssessmentResultResponse:
    session = owned_session(db, session_id, user_id, editing=True)
    questions, options, links = repository.get_questionnaire(db, session.assessment_version_id)
    version = catalog.get_assessment_version_by_id(db, session.assessment_version_id)
    scoring_version = resolve_scoring_version(version)
    responses = repository.get_responses(db, session_id)
    if scoring_version == "v2":
        validate_v2_questionnaire(db, questions, options, links)
        if len(responses) != 27 or {r.question_id for r in responses} != {q.id for q in questions}:
            raise AssessmentError("All 27 required V2 questions must be answered")
    scores = calculate_scores(questions, options, links, responses, scoring_version=scoring_version)
    if scoring_version == "v2" and (len(scores) != 9 or len({score.competency_id for score in scores}) != 9):
        raise AssessmentError("V2 requires nine scores before persisting a result", 409)
    repository.complete_session(db, session, scores, scoring_version)
    return get_assessment_result(db, session_id, user_id)
