"""Pure execution rules; callers lock and persist an attempt in one transaction."""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

from pydantic import ValidationError

from app.core.errors import DevelopmentError
from app.models.activity import Activity
from app.schemas.activity_content import ActivityContent, ContentStep, ExecutionState, StepSubmission


def read_content(activity: Activity) -> ActivityContent:
    try:
        content = ActivityContent.model_validate(activity.content)
    except ValidationError as error:
        raise DevelopmentError("Activity content is invalid or incomplete", 409) from error
    if (not activity.code or not activity.version or activity.level not in (1, 2, 3, 4)
            or content.status != "ready" or not any(step.type == activity.activity_type for step in content.steps)):
        raise DevelopmentError("Activity is not ready for structured execution", 409)
    return content


def is_ready(activity: Activity) -> bool:
    try:
        read_content(activity)
        return True
    except DevelopmentError:
        return False


def content_hash(content: ActivityContent) -> str:
    encoded = json.dumps(content.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def initial_state(activity: Activity) -> dict:
    content = read_content(activity)
    return ExecutionState(mode="structured", activity_code=activity.code,
                          activity_version=activity.version, content_hash=content_hash(content)).model_dump(mode="json")


def read_state(value: dict) -> ExecutionState:
    try:
        return ExecutionState.model_validate(value)
    except ValidationError as error:
        raise DevelopmentError("Stored activity execution state is invalid", 409) from error


def load_execution(activity: Activity, value: dict) -> tuple[ActivityContent, ExecutionState]:
    state = read_state(value)
    content = read_content(activity)
    if (state.mode != "structured" or state.activity_code != activity.code
            or state.activity_version != activity.version or state.content_hash != content_hash(content)
            or not set(state.completed_steps) <= {step.id for step in content.steps}):
        raise DevelopmentError("Activity definition does not match this attempt; publish a new activity version", 409)
    return content, state


def reachability(content: ActivityContent, state: ExecutionState) -> dict[str, bool | None]:
    reachable: dict[str, bool | None] = {}
    for step in content.steps:
        conditions: list[bool | None] = []
        for dependency in step.requires:
            parent = reachable[dependency.step_id]
            answer = state.answers.get(dependency.step_id)
            if parent is False:
                conditions.append(False)
            elif answer is None or parent is None:
                conditions.append(None)
            else:
                conditions.append(dependency.option_id is None or getattr(answer, "option_id", None) == dependency.option_id)
        reachable[step.id] = False if False in conditions else (None if None in conditions else True)
    return reachable


def progress(content: ActivityContent, state: ExecutionState) -> tuple[int, bool]:
    if content.completion_mode == "explicit":
        return 0, False
    reachable = reachability(content, state)
    required = [step.id for step in content.steps if step.required and reachable[step.id] is not False]
    completed = sum(step_id in state.answers for step_id in required)
    done = completed == len(required)
    percent = int((Decimal(completed) * 100 / len(required)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) if required else 100
    return (100 if done else min(99, percent)), done


def validate_answer(step: ContentStep, submission: StepSubmission) -> None:
    answer = submission.answer
    if answer.type != step.type:
        raise DevelopmentError("Answer type does not match this step")
    options = {option.id for option in step.options}
    if step.type in ("multiple_choice", "branching_scenario") and answer.option_id not in options:
        raise DevelopmentError("Unknown option for this step")
    if step.type == "ordering" and (set(answer.option_ids) != options or len(answer.option_ids) != len(options)):
        raise DevelopmentError("Ordering must include every option exactly once")
    if step.type in ("classification", "planning"):
        mapping = answer.assignments if step.type == "classification" else answer.allocations
        if set(mapping) != {item.id for item in step.items} or not set(mapping.values()) <= options:
            raise DevelopmentError("Every item must reference a valid category or planning slot")


def submit(content: ActivityContent, state: ExecutionState, step_id: str, data: StepSubmission) -> tuple[ExecutionState, list[str], bool]:
    step = next((item for item in content.steps if item.id == step_id), None)
    if step is None:
        raise DevelopmentError("Activity step not found", 404)
    validate_answer(step, data)
    feedback = [step.feedback] if step.feedback else []
    option_id = getattr(data.answer, "option_id", None)
    feedback += [option.feedback for option in step.options if option.id == option_id and option.feedback]
    if step_id in state.answers:
        if state.answers[step_id] != data.answer or state.reflections.get(step_id) != data.reflection:
            raise DevelopmentError("Completed steps cannot be changed; start another practice", 409)
        return state, feedback, False
    reachable = reachability(content, state)
    if reachable[step_id] is not True:
        raise DevelopmentError("Step dependencies have not been satisfied", 409)
    for earlier in content.steps:
        if earlier.id == step_id:
            break
        if earlier.required and reachable[earlier.id] is not False and earlier.id not in state.answers:
            raise DevelopmentError("Complete earlier required steps first", 409)
    updated = state.model_copy(deep=True)
    updated.completed_steps.append(step_id)
    updated.answers[step_id] = data.answer
    if data.reflection is not None:
        updated.reflections[step_id] = data.reflection
    return updated, feedback, True
