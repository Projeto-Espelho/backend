"""Decimal-only IPIP → project matrix → inferred soft-skill indices.

Option.value is already keyed. reverse_keyed is never applied to a response.
V2 competency raw_score is latent, unlike the V1 sum of competency items.
"""
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from app.core.development import ASSESSMENT_V2_COMPETENCY_CODES, ASSESSMENT_V2_TRAIT_CODES
from app.core.errors import AssessmentError
from app.models.assessment import Question, QuestionOption, AssessmentResponse, AssessmentResultScore
from app.models.competency import Competency
from app.models.personality import PersonalityTrait, QuestionTrait, AssessmentTraitScore
from app.services.assessment_definition_v2 import validate_questionnaire
from app.services.assessment_levels import score_level

SCORING_VERSION = "v2"
# Columns: O_proxy, C, E, A, N. Imaginação operationalizes Intellect/Imagination.
MATRIX = tuple(tuple(Decimal(value) for value in row) for row in (
    ("0", "-0.335", "0", "0.377", "-0.655"),
    ("0.248", "-0.379", "0.246", "0.409", "0"),
    ("0", "0.406", "0", "0", "-0.232"),
    ("0", "0", "0.409", "0", "-0.220"),
    ("0", "0", "0.393", "0", "0"),
    ("0", "0", "0", "0", "-0.537"),
))
BOUNDS = tuple(sum(map(abs, row), Decimal(0)) for row in MATRIX)


def require_raw_trait(raw: Decimal) -> None:
    if not raw.is_finite() or not 10 <= raw <= 50:
        raise ValueError("Raw trait score must be finite and between 10 and 50")


def normalize_trait(raw: Decimal) -> Decimal:
    require_raw_trait(raw)
    return ((raw - 10) / 40 * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def center_trait(raw: Decimal) -> Decimal:
    require_raw_trait(raw)
    return ((raw - 30) / 20).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def build_big_five_vector(centered: dict[str, Decimal]) -> tuple[Decimal, ...]:
    if (set(centered) != set(ASSESSMENT_V2_TRAIT_CODES)
            or any(not value.is_finite() or not -1 <= value <= 1 for value in centered.values())):
        raise ValueError("Exactly five finite centered IPIP traits in [-1, 1] are required")
    return (centered["imaginacao"], centered["conscienciosidade"], centered["extroversao"],
            centered["agradabilidade"], -centered["estabilidade_emocional"])


def matrix_transform(vector: tuple[Decimal, ...]) -> tuple[Decimal, ...]:
    if len(vector) != 5 or any(not value.is_finite() or not -1 <= value <= 1 for value in vector):
        raise ValueError("Matrix requires five finite factors in [-1, 1]")
    return tuple(sum((weight * factor for weight, factor in zip(row, vector)), Decimal(0)) for row in MATRIX)


def normalize_soft_skill(latent: Decimal, bound: Decimal) -> Decimal:
    if not latent.is_finite() or not bound.is_finite() or bound <= 0:
        raise ValueError("Latent score must be finite and theoretical bound positive")
    percent = 50 + 50 * (latent / bound)
    return max(Decimal(0), min(Decimal(100), percent)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_scores(
    questions: list[Question], options: list[QuestionOption], links: list[QuestionTrait],
    responses: list[AssessmentResponse], traits: list[PersonalityTrait], competencies: list[Competency],
    *, version_id: UUID,
) -> tuple[list[AssessmentResultScore], list[AssessmentTraitScore]]:
    validate_questionnaire(questions, options, links, traits, version_id=version_id)
    if len(responses) != 50 or {r.question_id for r in responses} != {q.id for q in questions}:
        raise AssessmentError("All 50 distinct IPIP questions must be answered")
    if (len(competencies) != 6 or {c.code for c in competencies} != set(ASSESSMENT_V2_COMPETENCY_CODES)
            or len({c.id for c in competencies}) != 6):
        raise AssessmentError("V2 requires exactly the six final soft skills", 409)
    associations = {link.question_id: link.trait_id for link in links}
    choices = {option.id: option for option in options}
    totals = {trait.id: Decimal(0) for trait in traits}
    for response in responses:
        chosen = choices.get(response.option_id)
        if chosen is None or chosen.question_id != response.question_id:
            raise AssessmentError("Stored option does not belong to question", 409)
        totals[associations[response.question_id]] += Decimal(chosen.value)
    trait_scores = [AssessmentTraitScore(
        trait_id=trait.id, raw_score=totals[trait.id],
        normalized_score=normalize_trait(totals[trait.id]), centered_score=center_trait(totals[trait.id]),
    ) for trait in traits]
    centered = {trait.code: center_trait(totals[trait.id]) for trait in traits}
    latent_scores = matrix_transform(build_big_five_vector(centered))
    skills = {c.code: c for c in competencies}
    scores = []
    for code, latent, bound in zip(ASSESSMENT_V2_COMPETENCY_CODES, latent_scores, BOUNDS):
        percent = normalize_soft_skill(latent, bound)
        scores.append(AssessmentResultScore(
            competency_id=skills[code].id,
            raw_score=latent.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
            normalized_score=percent, level=score_level(percent)[0],
        ))
    return scores, trait_scores
