"""Local operator CLI; PostgreSQL credentials/OS access are required. No public export API."""
import argparse
import json
from pathlib import Path
from datetime import datetime
from uuid import UUID
from sqlalchemy import select
from app.db.session import SessionLocal,engine
from app.models.research import ResearchStudy,ResearchParticipation,PersuasionPolicy
from app.models.engagement import EngagementEvent
from app.models.learning import PracticalSession,LearningJourney,LearningPath
from app.services.learning_support import now
from app.services.engagement_service import metrics


def create_study(db,definition):
    required={'code','title','protocol','consent_version','consent_text','policy_version','starts_at','ends_at'}
    if set(definition)!=required:raise ValueError('Supply exactly the documented protocol, consent, policy and period fields')
    if any(not isinstance(definition[k],str) or not definition[k].strip() for k in required-{'policy_version'}):raise ValueError('Study text and dates are required')
    if len(definition['code'])>80 or len(definition['title'])>180 or len(definition['consent_version'])>80:raise ValueError('Study identifiers exceed their limits')
    policy=db.scalar(select(PersuasionPolicy).where(PersuasionPolicy.version==definition['policy_version']))
    if policy is None:raise ValueError('Unknown policy version')
    start,end=datetime.fromisoformat(definition['starts_at']),datetime.fromisoformat(definition['ends_at'])
    if start.tzinfo is None or end.tzinfo is None or end<=start:raise ValueError('Use timezone-aware dates and a positive study period')
    existing=db.scalar(select(ResearchStudy).where(ResearchStudy.code==definition['code']))
    values={k:definition[k] for k in ('code','title','protocol','consent_version','consent_text')}
    values.update(policy_id=policy.id,starts_at=start,ends_at=end)
    if existing:
        if any(getattr(existing,k)!=v for k,v in values.items()):raise ValueError('Study definition is immutable; use a new study code')
        return existing
    study=ResearchStudy(**values,is_active=False);db.add(study);db.flush();return study


def export_study(db,study_id):
    study=db.get(ResearchStudy,study_id)
    if study is None:raise ValueError('Study not found')
    rows=[]
    for participant in db.scalars(select(ResearchParticipation).where(ResearchParticipation.study_id==study_id).order_by(ResearchParticipation.pseudonym)):
        start=max(study.starts_at,participant.assigned_at);end=min(study.ends_at,participant.withdrawn_at or now(),now())
        if end<=start:continue
        summary=metrics(db,participant.user_id,start=start,end=end,retention_origin=participant.assigned_at)
        events=list(db.scalars(select(EngagementEvent).where(EngagementEvent.user_id==participant.user_id,EngagementEvent.occurred_at>=start,EngagementEvent.occurred_at<end)))
        exposures=[e for e in events if e.kind in ('strategy_presented','strategy_used') and e.context.get('participation_id')==str(participant.id)]
        practical_rows=list(db.execute(select(PracticalSession,LearningPath.code).join(LearningJourney,LearningJourney.id==PracticalSession.journey_id).join(LearningPath,LearningPath.id==LearningJourney.path_id).where(LearningJourney.user_id==participant.user_id,PracticalSession.completed_at>=start,PracticalSession.completed_at<end)))
        performance={}
        for assessment,code in practical_rows:
            performance.setdefault(code,{})[assessment.phase]={'score':assessment.points/assessment.maximum_points*100,'baseline_valid':assessment.baseline_valid}
        for values in performance.values():
            initial,final=values.get('initial'),values.get('final')
            values['evolution_pp']=final['score']-initial['score'] if initial and final and initial['baseline_valid'] else None
        # No IDs of users, attempts, answers, private reflections, comments or trait scores.
        metrics_allowed=('active_days','weekly_frequency','activities_started','activities_completed','activities_abandoned','completion_rate','abandonment_rate','active_seconds_estimated','elapsed_seconds','retention_day_7','retention_day_30','experience_ratings','mean_satisfaction','mean_usefulness','practical_assessments_completed')
        rows.append({'pseudonym':str(participant.pseudonym),'group':participant.assigned_group,'period_start':start,'period_end':end,
            'withdrawn':participant.withdrawn_at is not None,'policy_version':db.get(PersuasionPolicy,participant.policy_id).version,
            'timezone':summary['timezone'],'metrics':{k:summary[k] for k in metrics_allowed},'practical_performance':performance,
            'exposures':[{'strategy':e.context['strategy_code'],'event':e.kind,'at':e.occurred_at} for e in exposures],
            'preference_changes':[{'at':e.occurred_at,**e.context} for e in events if e.kind=='preferences_changed']})
    return {'study_code':study.code,'exported_at':now(),'interpretation':'Dados pseudonimizados para análise; não constituem conclusões causais ou escalas validadas.','participants':rows}


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    create=sub.add_parser('create');create.add_argument('--definition',type=Path,required=True)
    for command in ('activate','deactivate','export'):
        child=sub.add_parser(command);child.add_argument('--study-id',type=UUID,required=True)
    args=parser.parse_args()
    if engine.url.host!='localhost' or engine.url.query:raise SystemExit('This operator command is restricted to the configured local PostgreSQL')
    with SessionLocal.begin() as db:
        if args.command=='create':
            study=create_study(db,json.loads(args.definition.read_text()));print(json.dumps({'id':str(study.id),'active':study.is_active}))
        elif args.command=='export':print(json.dumps(export_study(db,args.study_id),ensure_ascii=False,default=str))
        else:
            study=db.scalar(select(ResearchStudy).where(ResearchStudy.id==args.study_id).with_for_update())
            if study is None:raise SystemExit('Study not found')
            if args.command=='activate' and study.ends_at<=now():raise SystemExit('An ended study cannot be activated')
            study.is_active=args.command=='activate';print(json.dumps({'id':str(study.id),'active':study.is_active}))

if __name__=='__main__':main()
