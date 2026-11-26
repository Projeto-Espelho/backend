"""Independent scopes for historical assessment, IPIP assessment and activity catalog."""

OFFICIAL_ASSESSMENT_VERSION = 2
ASSESSMENT_V1_COMPETENCY_CODES = (
    "criatividade", "resolucao", "critico", "gestao_tempo", "gestao_estresse",
    "lideranca", "comunicacao", "motivacao", "assertividade",
)
ASSESSMENT_V2_TRAIT_CODES = (
    "extroversao", "agradabilidade", "conscienciosidade",
    "estabilidade_emocional", "imaginacao",
)
ASSESSMENT_V2_COMPETENCY_CODES = (
    "comprometimento", "gestao_tempo", "gestao_estresse",
    "comunicacao", "motivacao", "assertividade",
)
ACTIVITY_CATALOG_COMPETENCY_CODES = ASSESSMENT_V1_COMPETENCY_CODES
# Runtime activity/progress scope also accepts future coverage of the V2 skills.
DEVELOPMENT_COMPETENCY_CODES = tuple(dict.fromkeys(
    ACTIVITY_CATALOG_COMPETENCY_CODES + ASSESSMENT_V2_COMPETENCY_CODES
))
ACTIVE_ATTEMPT_STATUSES = ("not_started", "in_progress")
