"""Shared competency scope for the official assessment, catalog and progress."""

OFFICIAL_ASSESSMENT_VERSION = 1
ASSESSMENT_TRAIT_CODES = (
    "extroversao", "agradabilidade", "conscienciosidade",
    "estabilidade_emocional", "imaginacao",
)
ASSESSMENT_COMPETENCY_CODES = (
    "comprometimento", "gestao_tempo", "gestao_estresse",
    "comunicacao", "motivacao", "assertividade",
)
ACTIVITY_CATALOG_COMPETENCY_CODES = ASSESSMENT_COMPETENCY_CODES
DEVELOPMENT_COMPETENCY_CODES = ASSESSMENT_COMPETENCY_CODES
ACTIVE_ATTEMPT_STATUSES = ("not_started", "in_progress")
