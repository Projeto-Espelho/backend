from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AssessmentError
from app.core.development import ASSESSMENT_TRAIT_CODES, ASSESSMENT_COMPETENCY_CODES
from app.models.competency import Competency
from app.models.assessment import AssessmentSession, AssessmentVersion
from app.repositories import assessment_repository as catalog
from app.repositories import assessment_session_repository as repository
from app.schemas.assessment_flow import (
    ActiveAssessmentResponse, AssessmentAnswerCreate, AssessmentOptionResponse,
    AssessmentQuestionResponse, AssessmentResponsesCreate, AssessmentResponsesResponse,
    AssessmentResultResponse, AssessmentScoreResponse, AssessmentSessionDetail,
    AssessmentSessionResponse, AssessmentTraitScoreResponse,
)
from app.services.assessment_scoring import SCORING_VERSION, calculate_scores
from app.services.assessment_levels import score_level
from app.services.assessment_definition import require_official_version, get_traits, validate_questionnaire


def active_version(db: Session) -> AssessmentVersion:
    version = repository.get_active_version(db)
    if version is None:
        raise AssessmentError("No published assessment available", 404)
    require_official_version(version)
    return version


def questionnaire(db: Session, version: AssessmentVersion) -> ActiveAssessmentResponse:
    instrument = catalog.get_assessment_instrument_by_id(db, version.instrument_id)
    questions, options, links = repository.get_questionnaire(db, version.id)
    require_official_version(version)
    validate_questionnaire(questions, options, links, get_traits(db), version_id=version.id)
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
    version = catalog.get_assessment_version_by_id(db, session.assessment_version_id)
    require_official_version(version)
    if editing:
        validate_questionnaire(*repository.get_questionnaire(db, version.id), get_traits(db), version_id=version.id)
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
    codes = ASSESSMENT_COMPETENCY_CODES
    if result.scoring_version != SCORING_VERSION:
        raise AssessmentError("Unsupported result scoring version", 409)
    rows = repository.get_result_scores(db, result.id)
    if (len(rows) != len(codes) or {c.code for _, c in rows} != set(codes)
            or len({score.competency_id for score, _ in rows}) != len(codes)):
        raise AssessmentError("Result requires the six official competency scores", 409)
    rows.sort(key=lambda row: codes.index(row[1].code))
    scores = []
    for score, competency in rows:
        try:
            label, number = score_level(score.normalized_score)
        except ValueError as error:
            raise AssessmentError("Invalid persisted competency score", 409) from error
        if score.level != label:
            raise AssessmentError("Persisted score level does not match its normalized score", 409)
        scores.append(AssessmentScoreResponse(
            competency_id=competency.id, code=competency.code, name=competency.name,
            raw_score=score.raw_score, normalized_score=score.normalized_score,
            level=score.level, level_number=number,
        ))
    trait_rows = repository.get_trait_scores(db, result.id)
    expected_traits = ASSESSMENT_TRAIT_CODES
    if (len(trait_rows) != len(expected_traits)
            or {trait.code for _, trait in trait_rows} != set(expected_traits)):
        raise AssessmentError("Result requires the five official trait scores", 409)
    trait_rows.sort(key=lambda row: expected_traits.index(row[1].code))
    trait_scores = [AssessmentTraitScoreResponse(
        trait_id=trait.id, code=trait.code, name=trait.name, raw_score=score.raw_score,
        normalized_score=score.normalized_score, centered_score=score.centered_score,
    ) for score, trait in trait_rows]
    # Select with Decimal before converting numbers for the JSON response.
    focus = min(rows, key=lambda row: row[0].normalized_score)[1].id
    return AssessmentResultResponse(
        id=result.id, assessment_id=session.id, completed_at=session.completed_at,
        scoring_version=result.scoring_version, scores=scores, trait_scores=trait_scores,
        focus_competency_id=focus,
    )


def complete_assessment(db: Session, session_id: UUID, user_id: UUID) -> AssessmentResultResponse:
    try:
        session = owned_session(db, session_id, user_id, editing=True)
        version = catalog.get_assessment_version_by_id(db, session.assessment_version_id)
        questions, options, links = repository.get_questionnaire(db, session.assessment_version_id)
        responses = repository.get_responses(db, session_id)
        competencies = list(db.scalars(select(Competency).where(
            Competency.code.in_(ASSESSMENT_COMPETENCY_CODES),
        )))
        scores, traits = calculate_scores(questions, options, links, responses, get_traits(db), competencies,
                                          version_id=version.id)
        codes = ASSESSMENT_COMPETENCY_CODES
        if len(scores) != len(codes) or len({s.competency_id for s in scores}) != len(codes):
            raise AssessmentError("Incorrect number of competency scores before persistence", 409)
        if len(traits) != 5:
            raise AssessmentError("Incorrect number of trait scores before persistence", 409)
        repository.complete_session(db, session, scores, SCORING_VERSION, traits)
        result = get_assessment_result(db, session_id, user_id)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise
