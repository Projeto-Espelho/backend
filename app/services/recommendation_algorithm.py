"""Recommendation dispatch follows the persisted scoring version."""
from app.core.errors import DevelopmentError
from app.services import recommendation_algorithm_v1 as v1, recommendation_algorithm_v2 as v2

ALGORITHMS = {"v1": v1, "v2": v2}


def get_algorithm(scoring_version: str):
    try:
        return ALGORITHMS[scoring_version]
    except KeyError as error:
        raise DevelopmentError("Unsupported result scoring/recommendation version", 409) from error
