"""Versioned JSON contract. No inferred educational answers or feedback."""
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, StringConstraints(strict=True, pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=10000)]
ActivityType = Literal["guided_exercise", "classification", "multiple_choice", "ordering", "planning", "branching_scenario"]


class ContentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ContentOption(ContentModel):
    id: Identifier
    label: Text
    feedback: Text | None = None


class ContentItem(ContentModel):
    id: Identifier
    label: Text


class StepDependency(ContentModel):
    step_id: Identifier
    option_id: Identifier | None = None


class ContentStep(ContentModel):
    id: Identifier
    type: ActivityType
    prompt: Text
    required: bool = True
    options: list[ContentOption] = Field(default_factory=list, max_length=200)
    items: list[ContentItem] = Field(default_factory=list, max_length=200)
    requires: list[StepDependency] = Field(default_factory=list, max_length=100)
    feedback: Text | None = None

    @model_validator(mode="after")
    def valid_shape(self) -> Self:
        for values in (self.options, self.items):
            if len({value.id for value in values}) != len(values):
                raise ValueError("Step identifiers must be unique")
        if self.type != "guided_exercise" and not self.options:
            raise ValueError("Interactive step requires its actual options/categories/slots")
        if self.type in ("classification", "planning") and not self.items:
            raise ValueError("Classification/planning requires actual items")
        if self.type not in ("classification", "planning") and self.items:
            raise ValueError("Items are only supported by classification/planning")
        if self.type == "guided_exercise" and self.options:
            raise ValueError("Guided exercises use free text rather than options")
        if len({dependency.step_id for dependency in self.requires}) != len(self.requires):
            raise ValueError("Duplicate step dependency")
        return self


class ActivityContent(ContentModel):
    schema_version: Literal[1] = 1
    status: Literal["draft", "ready"]
    introduction: Text
    completion_mode: Literal["required_steps", "explicit"] = "required_steps"
    steps: list[ContentStep] = Field(default_factory=list, max_length=100)
    final_reflection: Text | None = None

    @model_validator(mode="after")
    def valid_graph(self) -> Self:
        previous: dict[str, ContentStep] = {}
        for step in self.steps:
            if step.id in previous:
                raise ValueError("Step IDs must be unique")
            for dependency in step.requires:
                parent = previous.get(dependency.step_id)
                if parent is None:
                    raise ValueError("Dependencies must reference an earlier step (no cycles)")
                if dependency.option_id is not None:
                    if parent.type not in ("multiple_choice", "branching_scenario"):
                        raise ValueError("Conditional branches require a choice step")
                    if dependency.option_id not in {option.id for option in parent.options}:
                        raise ValueError("Branch references an unknown option")
            previous[step.id] = step
        if self.status == "ready":
            if not self.steps:
                raise ValueError("Ready content requires actual executable steps")
            if self.completion_mode == "required_steps" and not any(step.required for step in self.steps):
                raise ValueError("Automatic completion requires a required step")
            if self.completion_mode == "explicit" and any(step.required or step.type != "guided_exercise" for step in self.steps):
                raise ValueError("Explicit completion is for open guided exercises with optional steps")
        return self


class GuidedAnswer(ContentModel):
    type: Literal["guided_exercise"]
    text: Text


class ChoiceAnswer(ContentModel):
    type: Literal["multiple_choice", "branching_scenario"]
    option_id: Identifier


class OrderingAnswer(ContentModel):
    type: Literal["ordering"]
    option_ids: list[Identifier] = Field(min_length=1, max_length=200)


class ClassificationAnswer(ContentModel):
    type: Literal["classification"]
    assignments: dict[Identifier, Identifier] = Field(min_length=1, max_length=200)


class PlanningAnswer(ContentModel):
    type: Literal["planning"]
    allocations: dict[Identifier, Identifier] = Field(min_length=1, max_length=200)


StepAnswer = Annotated[GuidedAnswer | ChoiceAnswer | OrderingAnswer | ClassificationAnswer | PlanningAnswer, Field(discriminator="type")]


class StepSubmission(ContentModel):
    answer: StepAnswer
    reflection: Text | None = None


class ExecutionState(ContentModel):
    schema_version: Literal[1] = 1
    mode: Literal["structured"] = "structured"
    activity_code: str = Field(min_length=1, max_length=160)
    activity_version: int = Field(ge=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    completed_steps: list[Identifier] = Field(default_factory=list, max_length=100)
    answers: dict[Identifier, StepAnswer] = Field(default_factory=dict, max_length=100)
    reflections: dict[Identifier, Text] = Field(default_factory=dict, max_length=100)

    @model_validator(mode="after")
    def coherent_answers(self) -> Self:
        if len(self.completed_steps) != len(set(self.completed_steps)):
            raise ValueError("Completed step IDs must be unique")
        if set(self.answers) != set(self.completed_steps) or not set(self.reflections) <= set(self.answers):
            raise ValueError("Execution answers/reflections must match completed steps")
        return self
