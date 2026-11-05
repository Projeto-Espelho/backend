from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import jwt
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import JWT_SECRET_KEY, JWT_ALGORITHM
from app.models.assessment import (
    AssessmentInstrument, AssessmentVersion, Question, QuestionOption, QuestionCompetency,
    AssessmentSession, AssessmentResponse, AssessmentResult, AssessmentResultScore,
)
from app.models.competency import Competency
from app.repositories import assessment_session_repository
from app.seed import seed_assessment
from app.services.assessment_scoring import calculate_scores, score_level
from conftest import register_and_login


def start(client, auth):
    response = client.post('/assessments/start', headers=auth)
    assert response.status_code == 201, response.text
    return response.json()['id']


def questionnaire(client, auth):
    response = client.get('/assessments/active', headers=auth)
    assert response.status_code == 200, response.text
    return response.json()


def answers_for(client, auth, seeded, value=3):
    questions = questionnaire(client, auth)['questions']
    with Session(seeded) as db:
        choices = {str(o.question_id): str(o.id) for o in db.scalars(
            select(QuestionOption).where(QuestionOption.value == value))}
    return [{'question_id': q['id'], 'option_id': choices[q['id']]} for q in questions]


def submit(client, auth, session_id, answers):
    return client.post(f'/assessments/{session_id}/responses', headers=auth, json={'responses': answers})


def test_authentication_and_catalog(client, auth):
    assert client.get('/assessments/active').status_code == 401
    assert client.post('/assessments/start').status_code == 401
    assert client.get('/assessments/active', headers={'Authorization': 'Bearer invalid'}).status_code == 401
    expired = jwt.encode({'sub': str(uuid4()), 'exp': datetime.now(timezone.utc) - timedelta(seconds=1)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    assert client.get('/assessments/active', headers={'Authorization': f'Bearer {expired}'}).status_code == 401
    assert client.get('/users/me', headers=auth).status_code == 200
    assert client.post('/auth/login', json={'email': 'ana@example.com', 'password': 'wrong'}).status_code == 401
    assert client.post('/auth/register', json={'name': 'Duplicate', 'email': 'ana@example.com', 'password': 'x'}).status_code == 409
    data = questionnaire(client, auth)
    assert data['version'] == 1
    assert len(data['questions']) == 6
    assert [q['sort_order'] for q in data['questions']] == list(range(1, 7))
    for q in data['questions']:
        assert [o['sort_order'] for o in q['options']] == [1, 2, 3, 4]
        for o in q['options']:
            assert set(o) == {'id', 'text', 'sort_order'}
            assert len(o['text']) <= 150


def test_sessions_are_bound_to_authenticated_user(client, auth, seeded):
    owner = client.get('/users/me', headers=auth).json()['id']
    other = register_and_login(client, 'other@example.com')
    session_id = start(client, auth)
    with Session(seeded) as db:
        session = db.get(AssessmentSession, __import__('uuid').UUID(session_id))
        assert str(session.user_id) == owner
        assert session.status == 'in_progress'
    for path, method, body in [('', 'get', None), ('/result', 'get', None), ('/complete', 'post', None),
                               ('/responses', 'post', {'responses': [{'question_id': str(uuid4()), 'option_id': str(uuid4())}]})]:
        kwargs = {'headers': other}
        if body: kwargs['json'] = body
        assert getattr(client, method)(f'/assessments/{session_id}{path}', **kwargs).status_code == 404
        assert getattr(client, method)(f'/assessments/{session_id}{path}', **({'json': body} if body else {})).status_code == 401
    assert client.get(f'/assessments/{uuid4()}', headers=auth).status_code == 404


def test_answers_validate_relationships_and_are_atomic(client, auth, seeded):
    session_id = start(client, auth)
    questions = questionnaire(client, auth)['questions']
    good = {'question_id': questions[0]['id'], 'option_id': questions[0]['options'][0]['id']}
    bad = {'question_id': questions[1]['id'], 'option_id': questions[0]['options'][0]['id']}
    assert submit(client, auth, session_id, [good, bad]).status_code == 400
    assert client.get(f'/assessments/{session_id}', headers=auth).json()['responses'] == []
    assert submit(client, auth, session_id, [good, good]).status_code == 400
    assert submit(client, auth, session_id, [good | {'score': 100}]).status_code == 422
    assert submit(client, auth, session_id, [good | {'question_id': str(uuid4())}]).status_code == 400
    # A real question and option from another version must also be rejected.
    with Session(seeded) as db:
        instrument = db.scalar(select(AssessmentInstrument))
        version = AssessmentVersion(instrument_id=instrument.id, version=2)
        db.add(version); db.flush()
        q = Question(assessment_version_id=version.id, code='OTHER', text='Other', sort_order=1)
        db.add(q); db.flush()
        option = QuestionOption(question_id=q.id, label='Other', value=1, sort_order=1)
        db.add(option); db.commit()
        foreign = {'question_id': str(q.id), 'option_id': str(option.id)}
    assert submit(client, auth, session_id, [foreign]).status_code == 400
    assert submit(client, auth, session_id, [good]).status_code == 200
    updated = good | {'option_id': questions[0]['options'][1]['id']}
    assert submit(client, auth, session_id, [updated]).status_code == 200
    assert client.get(f'/assessments/{session_id}', headers=auth).json()['responses'] == [updated]
    with Session(seeded) as db:
        assert db.scalar(select(func.count()).select_from(AssessmentResponse)) == 1
    assert client.post(f'/assessments/{session_id}/complete', headers=auth).status_code == 400
    assert client.get(f'/assessments/{session_id}/result', headers=auth).status_code == 404


@pytest.mark.parametrize(('value', 'percent', 'level'), [(0, 0, 'Inicial'), (1, 33, 'Em desenvolvimento'), (2, 67, 'Intermediário'), (3, 100, 'Avançado')])
def test_completion_persists_scores(client, auth, seeded, value, percent, level):
    session_id = start(client, auth)
    answers = answers_for(client, auth, seeded, value)
    assert submit(client, auth, session_id, answers).status_code == 200
    response = client.post(f'/assessments/{session_id}/complete', headers=auth)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['scoring_version'] == 'v1'
    assert result['assessment_id'] == session_id
    assert result['completed_at']
    assert [s['code'] for s in result['scores']] == ['criatividade', 'resolucao', 'critico']
    for score in result['scores']:
        assert score['raw_score'] == value * 2
        assert score['normalized_score'] == percent
        assert score['level'] == level
    assert result['focus_competency_id'] == result['scores'][0]['competency_id']
    assert client.get(f'/assessments/{session_id}/result', headers=auth).json() == result
    assert client.get(f'/assessments/{session_id}', headers=auth).json()['status'] == 'completed'
    assert client.post(f'/assessments/{session_id}/complete', headers=auth).status_code == 409
    assert submit(client, auth, session_id, answers).status_code == 409
    with Session(seeded) as db:
        assert db.scalar(select(func.count()).select_from(AssessmentResult)) == 1
        assert db.scalar(select(func.count()).select_from(AssessmentResultScore)) == 3


def test_rounding_83_percent(client, auth, seeded):
    session_id = start(client, auth)
    answers = answers_for(client, auth, seeded)
    lower = answers_for(client, auth, seeded, 2)
    answers[0] = lower[0]
    submit(client, auth, session_id, answers)
    result = client.post(f'/assessments/{session_id}/complete', headers=auth).json()
    score = next(s for s in result['scores'] if s['code'] == 'resolucao')
    assert (score['raw_score'], score['normalized_score'], score['level']) == (5, 83, 'Avançado')
    assert result['focus_competency_id'] == score['competency_id']


@pytest.mark.parametrize(('percent', 'expected'), [(0, 'Inicial'), (24, 'Inicial'), (25, 'Em desenvolvimento'), (49, 'Em desenvolvimento'), (50, 'Intermediário'), (74, 'Intermediário'), (75, 'Avançado'), (100, 'Avançado')])
def test_level_boundaries(percent, expected):
    assert score_level(Decimal(percent))[0] == expected


def test_reverse_weight_and_nonzero_scale():
    competency = uuid4()
    q1 = Question(id=uuid4(), is_required=True)
    q2 = Question(id=uuid4(), is_required=True)
    options = [QuestionOption(id=uuid4(), question_id=q.id, value=value) for q in (q1, q2) for value in range(1, 5)]
    links = [QuestionCompetency(question_id=q1.id, competency_id=competency, weight=Decimal(2), reverse_scored=True),
             QuestionCompetency(question_id=q2.id, competency_id=competency, weight=Decimal(1), reverse_scored=False)]
    responses = [AssessmentResponse(question_id=q1.id, option_id=options[0].id),
                 AssessmentResponse(question_id=q2.id, option_id=options[4].id)]
    score = calculate_scores([q1, q2], options, links, responses)[0]
    # reverse(1) = 4: raw = 4*2+1 = 9; normalized = (9-3)/(12-3) = 67%.
    assert score.raw_score == 9
    assert score.normalized_score == 67
    q2.is_required = False
    assert calculate_scores([q1, q2], options, links, responses[:1])[0].normalized_score == 67


def test_seed_is_idempotent(seeded):
    with Session(seeded) as db, db.begin():
        before = {model: list(db.scalars(select(model.id))) for model in (Competency, AssessmentInstrument, AssessmentVersion, Question, QuestionOption)}
        seed_assessment(db)
        after = {model: list(db.scalars(select(model.id))) for model in before}
        assert before == after
        assert [len(after[m]) for m in before] == [3, 1, 1, 6, 24]
        assert db.scalar(select(func.count()).select_from(QuestionCompetency)) == 6


def test_catalog_options_and_associations(client, auth, seeded):
    with Session(seeded) as db:
        version = AssessmentVersion(instrument_id=db.scalar(select(AssessmentInstrument.id)), version=2)
        db.add(version); db.flush()
        question = Question(assessment_version_id=version.id, code='Q1', text='Draft', sort_order=1)
        db.add(question); db.commit()
        question_id = str(question.id)
        competency_id = str(db.scalar(select(Competency.id)))
    body = {'question_id': question_id, 'label': '  Option  ', 'value': 3, 'sort_order': 1}
    response = client.post('/question-options', headers=auth, json=body)
    assert response.status_code == 201
    option = response.json()
    assert option['label'] == 'Option' and 'value' not in option
    assert client.get(f"/question-options/{option['id']}", headers=auth).json() == option
    assert client.get(f'/question-options/question/{question_id}', headers=auth).json() == [option]
    for invalid in ({'label': '   '}, {'sort_order': 0}, {'value': 1.2}, {'value': True}):
        assert client.post('/question-options', headers=auth, json=body | invalid).status_code == 422
    assert client.post('/question-options', headers=auth, json=body | {'question_id': str(uuid4())}).status_code == 404
    link = {'question_id': question_id, 'competency_id': competency_id, 'weight': 1, 'reverse_scored': True}
    assert client.post('/question-competencies', headers=auth, json=link).status_code == 201
    assert client.post('/question-competencies', headers=auth, json=link).status_code == 409
    assert client.post('/question-competencies', headers=auth, json=link | {'competency_id': str(uuid4())}).status_code == 404
    assert client.post('/question-competencies', headers=auth, json=link | {'weight': 0}).status_code == 422
    assert len(client.get(f'/question-competencies/question/{question_id}', headers=auth).json()) == 1
    published = questionnaire(client, auth)['questions'][0]['id']
    assert client.post('/question-options', headers=auth, json=body | {'question_id': published}).status_code == 409
    assert client.post('/question-competencies', headers=auth, json=link | {'question_id': published}).status_code == 409
    assert client.post('/questions', json={'assessment_version_id': questionnaire(client, auth)['id'], 'code': 'NEW', 'text': 'New', 'sort_order': 7}).status_code == 409


def test_completion_rolls_back_on_database_failure(client, auth, seeded, monkeypatch):
    session_id = start(client, auth)
    submit(client, auth, session_id, answers_for(client, auth, seeded))
    # Fail after the result is flushed, before the scores/session transaction commits.
    original = Session.commit
    def fail_commit(db):
        if any(isinstance(item, AssessmentResultScore) for item in db.new):
            raise RuntimeError('Simulated persistence failure')
        return original(db)
    monkeypatch.setattr(Session, 'commit', fail_commit)
    with pytest.raises(RuntimeError, match='Simulated persistence failure'):
        client.post(f'/assessments/{session_id}/complete', headers=auth)
    with Session(seeded) as db:
        assert db.scalar(select(func.count()).select_from(AssessmentResult)) == 0
        assert db.scalar(select(func.count()).select_from(AssessmentResultScore)) == 0
        assert db.scalar(select(AssessmentSession.status)) == 'in_progress'


def test_cors(client):
    response = client.options('/assessments/active', headers={
        'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'authorization',
    })
    assert response.status_code == 200
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5173'
    response = client.options('/assessments/active', headers={
        'Origin': 'https://untrusted.example', 'Access-Control-Request-Method': 'GET',
    })
    assert 'access-control-allow-origin' not in response.headers


def test_concurrent_completion_is_serialized(client, auth, seeded):
    if seeded.dialect.name != 'postgresql':
        pytest.skip('Requires PostgreSQL row locks')
    session_id = start(client, auth)
    submit(client, auth, session_id, answers_for(client, auth, seeded))
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(f'/assessments/{session_id}/complete', headers=auth), range(2)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    with Session(seeded) as db:
        assert db.scalar(select(func.count()).select_from(AssessmentResult)) == 1
