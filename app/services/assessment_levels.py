"""Shared score levels for both instruments and recommendation algorithms."""
from decimal import Decimal

LEVELS = ((75, "Avançado", 4), (50, "Intermediário", 3), (25, "Em desenvolvimento", 2), (0, "Inicial", 1))


def score_level(percent: Decimal) -> tuple[str, int]:
    if not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("Normalized score must be finite and between 0 and 100")
    for minimum, label, number in LEVELS:
        if percent >= minimum:
            return label, number
    raise ValueError("Invalid normalized score")

