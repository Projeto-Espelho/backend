import json
import logging
import sys
from types import ModuleType, SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.agents import COMPETENCY_AGENT_CONFIGS
from app.agents.crew import build_activity_context, evaluate_activity_answer
from app.agents.tasks import ActivityAnswerEvaluation
from app.core.development import DEVELOPMENT_COMPETENCY_CODES
from app.core.errors import DevelopmentError
from app.models.activity import Activity
from app.models.competency import Competency
from app.models.progress import ActivityAttempt
from app.models.user import User
from app.schemas.activity_content import ActivityContent, ContentStep, StepSubmission
from app.seed import seed_assessment
from app.seed_activities import seed_activities
from app.services import activity_execution, progress_service


def test_evaluator_profiles_cover_all_official_competencies():
    assert set(COMPETENCY_AGENT_CONFIGS) == set(DEVELOPMENT_COMPETENCY_CODES)


def test_activity_context_includes_task_and_previous_answer():
    activity = Activity(
        code="gestao_tempo_exercicio", version=3, title="Planeje a entrega",
        description="Organize uma entrega com dependências.", instructions="Considere os prazos.",
        difficulty="Inicial", estimated_minutes=5, activity_type="guided_exercise",
    )
    competency = Competency(code="gestao_tempo", name="Gestão de Tempo", description="Planejamento.")
    content = ActivityContent.model_validate({
        "status": "ready",
        "introduction": "O relatório vence na sexta-feira.",
        "steps": [
            {"id": "priorizar", "type": "guided_exercise", "prompt": "O que fará primeiro?"},
            {"id": "contingencia", "type": "guided_exercise", "prompt": "Como lidará com o atraso?",
             "requires": [{"step_id": "priorizar"}]},
        ],
    })
    context = json.loads(build_activity_context(
        activity, competency, content, content.steps[1],
        {"priorizar": {"type": "guided_exercise", "text": "Vou listar as entregas."}},
        "Vou pedir os dados na segunda e revisar na quarta.",
    ))

    assert context["competency"]["code"] == "gestao_tempo"
    assert context["activity"]["complete_content"]["introduction"] == "O relatório vence na sexta-feira."
    assert context["current_step"]["prompt"] == "Como lidará com o atraso?"
    assert context["previous_answers"]["priorizar"]["text"] == "Vou listar as entregas."
    assert context["user_answer"] == "Vou pedir os dados na segunda e revisar na quarta."


@pytest.mark.parametrize(
    ("tracing_setting", "expected_tracing"),
    [(None, None), ("false", False), ("true", True)],
)
def test_evaluate_answer_uses_competency_agent_and_structured_result(
    monkeypatch, tracing_setting, expected_tracing
):
    calls = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            calls["agent"] = kwargs

    class FakeLLM:
        def __init__(self, **kwargs):
            calls["llm"] = kwargs

    class FakeTask:
        def __init__(self, **kwargs):
            calls["task"] = kwargs

    class FakeCrew:
        def __init__(self, **kwargs):
            calls["crew"] = kwargs

        def kickoff(self):
            return SimpleNamespace(pydantic=ActivityAnswerEvaluation(passed=False, feedback="Inclua um prazo."))

    fake_crewai = ModuleType("crewai")
    fake_crewai.Agent = FakeAgent
    fake_crewai.Crew = FakeCrew
    fake_crewai.LLM = FakeLLM
    fake_crewai.Process = SimpleNamespace(sequential="sequential")
    fake_crewai.Task = FakeTask
    monkeypatch.setitem(sys.modules, "crewai", fake_crewai)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-api-key")
    if tracing_setting is None:
        monkeypatch.delenv("CREWAI_TRACING_ENABLED", raising=False)
    else:
        monkeypatch.setenv("CREWAI_TRACING_ENABLED", tracing_setting)

    result = evaluate_activity_answer("gestao_tempo", '{"user_answer":"Vou me organizar."}')

    assert result.passed is False
    assert result.feedback == "Inclua um prazo."
    assert calls["agent"]["role"] == COMPETENCY_AGENT_CONFIGS["gestao_tempo"]["role"]
    assert calls["task"]["output_pydantic"] is ActivityAnswerEvaluation
    assert calls["crew"]["process"] == "sequential"
    assert calls["crew"]["tracing"] is expected_tracing


def test_evaluate_answer_uses_fallback_model_when_primary_is_unavailable(monkeypatch, caplog):
    logger = logging.getLogger("uvicorn.error")
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    logger.addHandler(caplog.handler)
    monkeypatch.setattr(logger, "propagate", False)
    models = []
    crew_attempts = 0

    class FakeLLM:
        def __init__(self, **kwargs):
            models.append(kwargs["model"])

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

    class FakeTask:
        def __init__(self, **kwargs):
            pass

    class UnavailableError(Exception):
        status_code = 404

    class FakeCrew:
        def __init__(self, **kwargs):
            pass

        def kickoff(self):
            nonlocal crew_attempts
            crew_attempts += 1
            if crew_attempts == 1:
                raise UnavailableError("Model not found")
            return SimpleNamespace(
                pydantic=ActivityAnswerEvaluation(passed=True, feedback="Resposta adequada.")
            )

    fake_crewai = ModuleType("crewai")
    fake_crewai.Agent = FakeAgent
    fake_crewai.Crew = FakeCrew
    fake_crewai.LLM = FakeLLM
    fake_crewai.Process = SimpleNamespace(sequential="sequential")
    fake_crewai.Task = FakeTask
    monkeypatch.setitem(sys.modules, "crewai", fake_crewai)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-api-key")

    try:
        result = evaluate_activity_answer("gestao_tempo", "{}")
    finally:
        logger.removeHandler(caplog.handler)

    assert result.passed is True
    assert models == [
        "gemini/gemini-3.5-flash-lite",
        "gemini/gemini-4-hydrogen",
    ]
    messages = [record.getMessage() for record in caplog.records]
    assert "Model gemini/gemini-3.5-flash-lite is unavailable; switching to gemini/gemini-4-hydrogen" in messages
    assert "Using model gemini/gemini-4-hydrogen for activity answer evaluation" in messages
    assert "Model gemini/gemini-4-hydrogen generated the activity evaluation response" in messages


def test_evaluate_answer_does_not_fallback_for_nonavailability_errors(monkeypatch):
    models = []

    class FakeLLM:
        def __init__(self, **kwargs):
            models.append(kwargs["model"])

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

    class FakeTask:
        def __init__(self, **kwargs):
            pass

    class FakeCrew:
        def __init__(self, **kwargs):
            pass

        def kickoff(self):
            raise RuntimeError("Invalid request")

    fake_crewai = ModuleType("crewai")
    fake_crewai.Agent = FakeAgent
    fake_crewai.Crew = FakeCrew
    fake_crewai.LLM = FakeLLM
    fake_crewai.Process = SimpleNamespace(sequential="sequential")
    fake_crewai.Task = FakeTask
    monkeypatch.setitem(sys.modules, "crewai", fake_crewai)
    monkeypatch.setenv("GOOGLE_API_KEY", "test-api-key")

    with pytest.raises(RuntimeError, match="Invalid request"):
        evaluate_activity_answer("gestao_tempo", "{}")

    assert models == ["gemini/gemini-3.5-flash-lite"]


def test_evaluate_answer_fails_explicitly_without_api_key(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(DevelopmentError, match="not configured") as error:
        evaluate_activity_answer("comprometimento", "{}")

    assert error.value.status_code == 503


def test_failed_open_answer_can_be_retried_and_only_pass_is_saved(db_engine, monkeypatch):
    with Session(db_engine) as db, db.begin():
        seed_assessment(db)
        seed_activities(db)
        user = User(name="Ana", email="activity-evaluation@example.com", password_hash="test")
        db.add(user)
        db.flush()
        activity = db.scalar(select(Activity).where(Activity.code == "comprometimento_o_que_eu_assumi"))
        attempt = ActivityAttempt(
            user_id=user.id,
            activity_id=activity.id,
            status="in_progress",
            progress_percent=0,
            execution_state=activity_execution.initial_state(activity),
        )
        db.add(attempt)
        db.flush()
        user_id, attempt_id = user.id, attempt.id

    evaluations = iter([
        ActivityAnswerEvaluation(passed=False, feedback="Inclua um prazo viável."),
        ActivityAnswerEvaluation(passed=True, feedback="Seu compromisso ficou claro e verificável."),
    ])
    monkeypatch.setattr(progress_service, "evaluate_activity_answer", lambda *_: next(evaluations))
    submission = StepSubmission.model_validate({
        "answer": {"type": "guided_exercise", "text": "Vou revisar os slides até quinta-feira."},
    })

    with Session(db_engine) as db:
        rejected = progress_service.submit_step(db, attempt_id, user_id, "identificar", submission)
        assert rejected.passed is False
        assert rejected.feedback[-1] == "Inclua um prazo viável."
        assert rejected.attempt.execution_state.answers == {}
        assert rejected.attempt.progress_percent == 0

        accepted = progress_service.submit_step(db, attempt_id, user_id, "identificar", submission)
        assert accepted.passed is True
        assert accepted.feedback[-1] == "Seu compromisso ficou claro e verificável."
        assert accepted.attempt.execution_state.answers["identificar"].text == "Vou revisar os slides até quinta-feira."
        assert accepted.attempt.progress_percent == 33
