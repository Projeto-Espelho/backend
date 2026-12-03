"""Idempotent learning definitions. No users or research participation are seeded."""
import json
from pathlib import Path
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import select
from app.models.activity import Activity, ActivityCompetency
from app.models.competency import Competency
from app.models.learning import LearningPath, LearningPathItem, PracticalForm
from app.models.engagement import AchievementDefinition, LearningChallenge
from app.models.research import PersuasionPolicy
from app.core.development import ASSESSMENT_COMPETENCY_CODES
from app.seed_common import ensure_values
from app.services.learning_support import digest

OBJECTIVES = {
    "comprometimento": "Definir e cumprir compromissos viáveis, antecipando impedimentos e comunicando mudanças.",
    "gestao_tempo": "Planejar demandas, priorizar entregas e adaptar a organização do trabalho.",
    "gestao_estresse": "Reconhecer pressão e negociar condições, prioridades e apoio de forma ponderada.",
    "comunicacao": "Comunicar com clareza, ouvir e confirmar entendimento conforme o público e o contexto.",
    "motivacao": "Identificar objetivos significativos e sustentar ações adaptando estratégias e esforço.",
    "assertividade": "Expressar opiniões e limites com respeito e negociar conflitos profissionais.",
}
ACHIEVEMENTS = [
    ("first_activity", "Primeira prática concluída", "Conclusão técnica de uma atividade de desenvolvimento."),
    ("first_journey", "Primeira jornada concluída", "Conclusão das atividades obrigatórias da jornada recomendada."),
    ("three_competencies", "Três competências praticadas", "Atividades concluídas em três competências distintas."),
    ("six_competencies", "Seis competências praticadas", "Atividades concluídas nas seis competências."),
    ("all_journeys", "Todas as jornadas concluídas", "Conclusão das seis jornadas recomendadas, sem implicar domínio comprovado."),
    ("weekly_goal", "Meta semanal atingida", "Cumprimento de uma meta de atividades distintas no período semanal."),
]

def upsert_definition(db, model, key, values):
    ident = uuid5(NAMESPACE_URL, 'softskills-lab/' + key)
    row = db.get(model, ident)
    if row is None:
        row = model(id=ident, **values)
        db.add(row)
        db.flush()
    else:
        ensure_values(row, values)
    return row


def seed_paths(db):
    for position, code in enumerate(ASSESSMENT_COMPETENCY_CODES, 1):
        competency = db.scalar(select(Competency).where(Competency.code == code))
        if competency is None:
            raise ValueError("Seed the official assessment and activity catalog before learning paths")
        path = upsert_definition(db, LearningPath, 'learning-path/'+code, dict(competency_id=competency.id,
            code=code, name=competency.name, description=f"Jornada de desenvolvimento em {competency.name}.",
            objective=OBJECTIVES[code], position=position, is_active=True))
        activities = list(db.scalars(select(Activity).join(ActivityCompetency).where(
            ActivityCompetency.competency_id == competency.id, Activity.is_active.is_(True),
        ).order_by(Activity.level, Activity.code)))
        for index, activity in enumerate(activities, 1):
            ident = uuid5(NAMESPACE_URL, 'softskills-lab/learning-item/'+activity.code)
            row = db.get(LearningPathItem, ident)
            if row:
                ensure_values(row, {'path_id':path.id, 'position':index})
                old = db.get(Activity, row.activity_id)
                if old.code != activity.code or old.version > activity.version:
                    raise ValueError('Conflicting learning item version')
                row.activity_id = activity.id
            else:
                db.add(LearningPathItem(id=ident,path_id=path.id,activity_id=activity.id,position=index))
    db.flush()


def seed_learning(db):
    seed_paths(db)
    from app.schemas.practical import PracticalDefinition
    forms = json.loads((Path(__file__).with_name('seed_data')/'practical_assessments.json').read_text())['forms']
    seen = set()
    for entry in forms:
        key = (entry['competency'],entry['phase'])
        if key in seen:
            raise ValueError('Duplicate practical form')
        seen.add(key)
        content = PracticalDefinition.model_validate(entry['content']).model_dump(mode='json')
        competency = db.scalar(select(Competency).where(Competency.code==entry['competency']))
        upsert_definition(db,PracticalForm,'practical/'+entry['competency']+'/'+entry['phase']+'/'+str(entry.get('version',1)),
            dict(competency_id=competency.id,version=entry.get('version',1),phase=entry['phase'],title=entry['title'],content=content,content_hash=digest(content),is_active=True))
    if seen != {(c,p) for c in ASSESSMENT_COMPETENCY_CODES for p in ('initial','final')}:
        raise ValueError('Six paired practical instruments are required')
    for code in ASSESSMENT_COMPETENCY_CODES:
        initial=next(f for f in forms if f['competency']==code and f['phase']=='initial')
        final=next(f for f in forms if f['competency']==code and f['phase']=='final')
        if initial.get('version',1)!=final.get('version',1):raise ValueError('Paired forms must share a version')
        for pre,post in zip(initial['content']['questions'],final['content']['questions']):
            if pre['skill']!=post['skill'] or pre['scenario']==post['scenario']:
                raise ValueError('Paired forms need equivalent skills and distinct scenarios')
    policy=json.loads((Path(__file__).with_name('seed_data')/'persuasion_policy.json').read_text())
    if not 0<policy['lower_boundary']<policy['upper_boundary']<100:
        raise ValueError('Invalid operational trait boundaries')
    from app.core.development import ASSESSMENT_TRAIT_CODES
    if set(policy['traits'])!=set(ASSESSMENT_TRAIT_CODES):raise ValueError('Policy requires all five traits')
    for bands in policy['traits'].values():
        if set(bands)!={'lower','intermediate','upper'}:raise ValueError('Policy requires three operational bands')
        if any(code not in policy['strategies'] for codes in bands.values() for code in codes):raise ValueError('Unknown strategy')
    version=policy.get('version',1)
    if type(version) is not int or version<1:raise ValueError('Policy version must be positive')
    upsert_definition(db,PersuasionPolicy,'persuasion-policy/'+str(version),dict(version=version,configuration=policy,is_active=True))
    for code,title,description in ACHIEVEMENTS:
        upsert_definition(db,AchievementDefinition,'achievement/'+code,dict(code=code,title=title,description=description))
    upsert_definition(db,LearningChallenge,'challenge/shared-practice',dict(code='shared_practice',title='Uma semana de prática compartilhada',
        description='Contribua voluntariamente com atividades distintas concluídas nesta semana. Planeje um pequeno momento de prática; o grupo acompanha somente quantidades agregadas.',target=10,path_id=None,is_active=True))
    db.flush()
