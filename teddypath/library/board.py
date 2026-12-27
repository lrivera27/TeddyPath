"""Board-only changes never install or execute a skill."""
from uuid import uuid4

from ..runner import routing, transitions
from ..skills.definition import fields_for, schedule
from .shared.history import board_settings, layout
from .shared.records import Skill


def arrange(skill: Skill, data: dict[str, object]) -> Skill:
    settings = board_settings(skill, data)
    positions = layout(data.get("layout"), len(skill["steps"]))

    return {**skill, **settings, "layout": positions, "revision": str(uuid4())}


def preview(skill: Skill, index: int | None) -> Skill:
    if index is not None and index > len(schedule(skill["steps"])):
        raise ValueError("This action is unavailable at the current step.")

    return {**skill, "index": index, "revision": str(uuid4())}


def preview_target(skill: Skill, index: int, result: object) -> int:
    steps = skill["steps"]
    order = schedule(steps)
    if index >= len(order):
        raise ValueError("This action is unavailable at the current step.")
    if len(order) != len(steps):
        return index + 1
    links = transitions([routing(fields_for(step)) for step in steps], False)
    link = links[index]
    if not link.choices:
        return link.following
    if not isinstance(result, str) or result not in link.choices:
        raise ValueError("Choose a result to preview.")
    return link.choices[result]
