"""Structured output contract for evaluating open-ended activity answers."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class ActivityAnswerEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    passed: bool
    feedback: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)]
