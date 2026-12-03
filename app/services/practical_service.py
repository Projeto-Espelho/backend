from app.core.errors import DevelopmentError
from app.models.learning import PracticalSession, PracticalForm, LearningJourney
from app.repositories import practical_repository as repo
from app.repositories import learning_repository as paths
from app.services import learning_service
from app.services.learning_support import now, digest, transactional
from app.schemas.practical import PracticalDefinition


def first_training(db, user_id, path_id):
    codes=[a.code for _,a in paths.items(db,path_id)]
    return min((a.started_at or a.created_at for a,_ in paths.attempts(db,user_id,codes)),default=None)


def availability(db, user_id, path_id):
    state=learning_service.progress(db,user_id,path_id)
    sessions=repo.sessions(db,state.journey_id) if state.journey_id else {}
    trained=first_training(db,user_id,path_id)
    return dict(path_id=path_id,journey_id=state.journey_id,
        initial_available=not state.assessment_required and trained is None,
        final_available=state.journey_id is not None and state.journey_progress==100,
        initial_session_id=getattr(sessions.get('initial'),'id',None),final_session_id=getattr(sessions.get('final'),'id',None),
        reason='A avaliação inicial deve ser concluída antes de qualquer prática nesta competência. A final é liberada após a jornada obrigatória. Sem baseline anterior válido, a evolução não é mensurada.')


def require_session(db,user_id,session_id):
    session=repo.owned(db,user_id,session_id)
    if session is None:raise DevelopmentError('Practical assessment session not found',404)
    form=db.get(PracticalForm,session.form_id)
    content=PracticalDefinition.model_validate(form.content)
    if session.content_hash!=form.content_hash or session.content_hash!=digest(content.model_dump(mode='json')):
        raise DevelopmentError('Practical assessment definition changed; publish a new version',409)
    return session,form,content


def get_session(db,user_id,session_id):
    session,form,content=require_session(db,user_id,session_id)
    final=repo.sessions(db,session.journey_id).get('final')
    result=None
    if session.completed_at:
        result=dict(points=session.points,maximum_points=session.maximum_points,score=session.points/session.maximum_points*100,
            baseline_valid=session.baseline_valid,completed_at=session.completed_at)
    return dict(id=session.id,journey_id=session.journey_id,form_id=form.id,competency_id=form.competency_id,
        phase=session.phase,version=form.version,status='completed' if session.completed_at else 'in_progress',
        questions=[q.model_dump(exclude={'reference_option_id','rationale'}) for q in content.questions],answers=session.answers,result=result,
        interpretation=content.interpretation,feedback=[dict(question_id=q.id,reference_option_id=q.reference_option_id,rationale=q.rationale) for q in content.questions] if final and final.completed_at else None)


@transactional
def start(db,user_id,path_id,data):
    journey=learning_service.ensure_journey(db,user_id,path_id)
    existing=repo.sessions(db,journey.id)
    if data.phase in existing:return get_session(db,user_id,existing[data.phase].id)
    allowed=availability(db,user_id,path_id)
    if not allowed[data.phase+'_available']:
        raise DevelopmentError('Practical assessment phase is not available',409)
    path=learning_service.require_path(db,path_id)
    initial=existing.get('initial')
    version=db.get(PracticalForm,initial.form_id).version if initial else None
    form=repo.form(db,path.competency_id,data.phase,version)
    if form is None:raise DevelopmentError('Practical assessment form not available',409)
    session=PracticalSession(journey_id=journey.id,form_id=form.id,phase=data.phase,content_hash=form.content_hash,answers={})
    db.add(session);db.flush()
    return get_session(db,user_id,session.id)


@transactional
def answer(db,user_id,session_id,data):
    session,form,content=require_session(db,user_id,session_id)
    if session.completed_at:raise DevelopmentError('Practical assessment is already completed',409)
    valid={q.id:{o.id for o in q.options} for q in content.questions}
    if any(q not in valid or o not in valid[q] for q,o in data.answers.items()):
        raise DevelopmentError('Invalid practical question or option')
    session.answers={**session.answers,**data.answers};db.flush()
    return get_session(db,user_id,session_id)


@transactional
def complete(db,user_id,session_id):
    session,form,content=require_session(db,user_id,session_id)
    if session.completed_at:return get_session(db,user_id,session_id)
    if set(session.answers)!={q.id for q in content.questions}:
        raise DevelopmentError('Answer every practical assessment question before completion')
    session.points=sum(session.answers[q.id]==q.reference_option_id for q in content.questions)
    session.maximum_points=len(content.questions)
    session.completed_at=now()
    journey=db.get(LearningJourney,session.journey_id)
    trained=first_training(db,user_id,journey.path_id)
    session.baseline_valid=session.phase=='initial' and (trained is None or session.completed_at<trained)
    db.flush()
    from app.services.engagement_service import record_event
    record_event(db,user_id,'practical_completed','practical:'+str(session.id),{'session_id':str(session.id),'journey_id':str(journey.id),'phase':session.phase})
    return get_session(db,user_id,session_id)


def evolution(db,user_id,path_id):
    state=learning_service.progress(db,user_id,path_id)
    sessions=repo.sessions(db,state.journey_id) if state.journey_id else {}
    initial,final=sessions.get('initial'),sessions.get('final')
    pre=initial.points/initial.maximum_points*100 if initial and initial.completed_at else None
    post=final.points/final.maximum_points*100 if final and final.completed_at else None
    valid=pre is not None and post is not None and initial.baseline_valid and db.get(PracticalForm,initial.form_id).version==db.get(PracticalForm,final.form_id).version
    return dict(path_id=path_id,journey_id=state.journey_id,initial_score=pre,final_score=post,
        evolution_pp=post-pre if valid else None,measured=bool(valid),
        reason='Diferença observada em pontos percentuais entre formas práticas equivalentes por definição operacional.' if valid else 'Evolução não mensurada: é necessário pré-teste anterior ao treinamento e pós-teste concluído da mesma versão.')
