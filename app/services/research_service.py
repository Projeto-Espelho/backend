import secrets
from collections import Counter
from sqlalchemy import select
from app.core.errors import DevelopmentError
from app.models.research import ResearchStudy,ResearchParticipation,PersuasionPolicy
from app.repositories import research_repository as repo
from app.services.learning_support import now,digest,transactional


def serialize_participation(db,row):
    return dict(id=row.id,study_id=row.study_id,consent_version=row.consent_version,assigned_group=row.assigned_group,
        assigned_at=row.assigned_at,withdrawn_at=row.withdrawn_at,policy_version=db.get(PersuasionPolicy,row.policy_id).version)


def studies(db,user_id):
    instant=now();result=[]
    for study in repo.studies(db,user_id):
        participant=repo.participation(db,user_id,study.id)
        result.append(dict(id=study.id,code=study.code,title=study.title,protocol=study.protocol,consent_version=study.consent_version,
            consent_text=study.consent_text,starts_at=study.starts_at,ends_at=study.ends_at,policy_version=db.get(PersuasionPolicy,study.policy_id).version,
            enrollment_available=study.is_active and study.starts_at<=instant<study.ends_at and participant is None,
            participation=serialize_participation(db,participant) if participant else None))
    return result


@transactional
def enroll(db,user_id,study_id,data):
    # User lock first, then study lock: stable order across enrollment/withdrawal.
    study=db.scalar(select(ResearchStudy).where(ResearchStudy.id==study_id).with_for_update())
    if study is None:raise DevelopmentError('Research study not found',404)
    existing=repo.participation(db,user_id,study_id)
    if existing:
        if not data.consent or data.consent_version!=existing.consent_version:raise DevelopmentError('Consent conflicts with recorded participation',409)
        return serialize_participation(db,existing)
    instant=now()
    if not data.consent or data.consent_version!=study.consent_version:
        raise DevelopmentError('Explicit consent to the current study document is required')
    if not study.is_active or not study.starts_at<=instant<study.ends_at:
        raise DevelopmentError('Research enrollment is unavailable',409)
    from app.services.persuasion_service import current_participation
    if current_participation(db,user_id):raise DevelopmentError('Only one simultaneous study participation is supported',409)
    # Random1:1 assignment in balanced pairs. Withdrawals never change prior allocation counts.
    counts=Counter(db.scalars(select(ResearchParticipation.assigned_group).where(ResearchParticipation.study_id==study_id)))
    group=secrets.choice(['control','experimental']) if counts['control']==counts['experimental'] else min(['control','experimental'],key=lambda g:counts[g])
    row=ResearchParticipation(user_id=user_id,study_id=study_id,consent_version=study.consent_version,
        consent_text_hash=digest(study.consent_text),assigned_group=group,policy_id=study.policy_id,assigned_at=instant)
    db.add(row);db.flush()
    from app.services.engagement_service import record_event
    record_event(db,user_id,'research_joined','research-join:'+str(row.id),{'participation_id':str(row.id)})
    return serialize_participation(db,row)


@transactional
def withdraw(db,user_id,study_id):
    row=repo.participation(db,user_id,study_id)
    if row is None:raise DevelopmentError('Research participation not found',404)
    if row.withdrawn_at is None:
        row.withdrawn_at=now()
        from app.services.engagement_service import record_event
        record_event(db,user_id,'research_withdrawn','research-withdraw:'+str(row.id),{'participation_id':str(row.id)})
    db.flush();return serialize_participation(db,row)
