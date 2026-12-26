"""Board-only changes never install or execute a skill."""
from uuid import uuid4

from ..skills.definition import schedule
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
