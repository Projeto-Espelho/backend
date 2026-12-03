from collections import Counter
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.research import PersuasionPolicy,PersuasiveProfile,ResearchParticipation,ResearchStudy
from app.repositories.learning_repository import latest_result
from app.repositories.assessment_session_repository import get_trait_scores
from app.services.preference_service import get_preferences
from app.services.learning_support import now,digest,transactional
from app.services import learning_service


def resolve(policy,traits,prefs,mode,context):
    cfg=policy.configuration
    bands={code:'lower' if value<cfg['lower_boundary'] else 'intermediate' if value<cfg['upper_boundary'] else 'upper' for code,value in traits.items()} if mode=='personalized' else {}
    reasons={};votes=Counter()
    if mode=='personalized':
        for code,band in bands.items():
            for strategy in cfg['traits'][code][band]:
                votes[strategy]+=1;reasons.setdefault(strategy,[]).append(code+':'+band)
        for strategy in cfg['always']:votes[strategy]+=1;reasons.setdefault(strategy,[]).append('apoio geral')
    else:
        for strategy in cfg['generic']:votes[strategy]=1;reasons[strategy]=['experiência genérica']
    selected={}
    for code in sorted(votes,key=lambda c:(-cfg['strategies'][c]['priority'],-votes[c],c)):
        definition=cfg['strategies'][code];family=definition['family']
        if definition['social'] and not prefs['social_enabled']:continue
        if family=='recognition' and not prefs['rewards_enabled']:continue
        if family=='goals' and not prefs['goals_enabled']:continue
        if family=='challenge' and (prefs['reduced_stimulation'] or context=='completed'):continue
        if family in selected:continue
        selected[family]=dict(code=code,category=definition['category'],message=definition['message'],reason='Seleção operacional: '+', '.join(reasons[code])+'. Preferências e contexto têm precedência.')
    if not any(v['code'] in ('private_reflection','collaboration','cooperation','balanced_participation') for v in selected.values()):
        d=cfg['strategies']['private_reflection'];selected['participation']=dict(code='private_reflection',category=d['category'],message=d['message'],reason='Alternativa individual disponível sem exigir participação social.')
    return list(selected.values()),bands


def current_participation(db,user_id):
    instant=now()
    return db.scalar(select(ResearchParticipation).join(ResearchStudy).where(ResearchParticipation.user_id==user_id,ResearchParticipation.withdrawn_at.is_(None),ResearchStudy.is_active.is_(True),ResearchStudy.starts_at<=instant,ResearchStudy.ends_at>instant).order_by(ResearchParticipation.assigned_at,ResearchParticipation.id).limit(1))


@transactional
def profile(db,user_id):
    prefs=get_preferences(db,user_id);participation=current_participation(db,user_id)
    policy=db.get(PersuasionPolicy,participation.policy_id) if participation else db.scalar(select(PersuasionPolicy).where(PersuasionPolicy.is_active.is_(True)).order_by(PersuasionPolicy.version.desc()).limit(1))
    if policy is None:raise DevelopmentError('Persuasion policy unavailable',409)
    result=latest_result(db,user_id)
    traits={t.code:float(s.normalized_score) for s,t in get_trait_scores(db,result.id)} if result else {}
    generic=not prefs['personalization_enabled'] or not traits or (participation and participation.assigned_group=='control')
    mode='generic' if generic else 'personalized'
    context=learning_service.recommendations(db,user_id).state
    inputs=dict(result=str(result.id) if result else None,traits=traits if not generic else {},preferences=prefs,policy=policy.version,participation=str(participation.id) if participation else None,mode=mode,context=context)
    fingerprint=digest(inputs)
    stored=db.scalar(select(PersuasiveProfile).where(PersuasiveProfile.user_id==user_id,PersuasiveProfile.input_hash==fingerprint))
    if stored is None:
        strategies,bands=resolve(policy,traits,prefs,mode,context)
        configuration=dict(mode=mode,strategies=strategies,trait_bands=bands,preferences=prefs,
            reminders_per_week=prefs['reminders_per_week'] if prefs['reminders_enabled'] else 0,
            suggested_weekly_target=2 if mode=='personalized' and bands.get('conscienciosidade')=='upper' and not prefs['reduced_stimulation'] else 1,
            social_optional=prefs['social_enabled'],interpretation=policy.configuration['interpretation'])
        stored=PersuasiveProfile(user_id=user_id,reference_result_id=result.id if result else None,policy_id=policy.id,
            participation_id=participation.id if participation else None,input_hash=fingerprint,configuration=configuration)
        db.add(stored);db.flush()
    return dict(id=stored.id,reference_result_id=stored.reference_result_id,participation_id=stored.participation_id,
        policy_version=policy.version,generated_at=stored.created_at,**stored.configuration)


@transactional
def exposure(db,user_id,data):
    stored=db.scalar(select(PersuasiveProfile).where(PersuasiveProfile.id==data.profile_id,PersuasiveProfile.user_id==user_id))
    if stored is None:raise DevelopmentError('Persuasive profile not found',404)
    if data.strategy_code not in {s['code'] for s in stored.configuration['strategies']}:
        raise DevelopmentError('Strategy does not belong to this profile')
    from app.services.engagement_service import record_event
    event=record_event(db,user_id,'strategy_'+data.action,'exposure:'+data.request_key,dict(profile_id=str(stored.id),strategy_code=data.strategy_code,participation_id=str(stored.participation_id) if stored.participation_id else None,policy_id=str(stored.policy_id)))
    return dict(id=event.id,kind=event.kind,occurred_at=event.occurred_at)
