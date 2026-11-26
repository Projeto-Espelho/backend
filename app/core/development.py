"""Independent scopes for the official IPIP assessment and activity catalog."""

OFFICIAL_ASSESSMENT_VERSION = 1
ACTIVITY_CATALOG_COMPETENCY_CODES = (
    "criatividade", "resolucao", "critico", "gestao_tempo", "gestao_estresse",
    "lideranca", "comunicacao", "motivacao", "assertividade",
)
ASSESSMENT_TRAIT_CODES = (
    "extroversao", "agradabilidade", "conscienciosidade",
    "estabilidade_emocional", "imaginacao",
)
ASSESSMENT_COMPETENCY_CODES = (
    "comprometimento", "gestao_tempo", "gestao_estresse",
    "comunicacao", "motivacao", "assertividade",
)
# Runtime activity/progress scope also accepts future coverage of the official skills.
DEVELOPMENT_COMPETENCY_CODES = tuple(dict.fromkeys(
    ACTIVITY_CATALOG_COMPETENCY_CODES + ASSESSMENT_COMPETENCY_CODES
))
ACTIVE_ATTEMPT_STATUSES = ("not_started", "in_progress")
