"""Local checkpoints contain only editable fields, never installation permissions or identity."""
from datetime import datetime, timezone
from typing import Final, NotRequired, TypedDict

from .definition import Definition, definition


class Position(TypedDict):
    x: float
    y: float
    incoming: NotRequired[str]
    outgoing: NotRequired[str]
    line: NotRequired[str]


class Draft(Definition):
    snap: NotRequired[bool]
    lines: NotRequired[str]
    layout: NotRequired[list[Position]]


class Commit(TypedDict):
    saved: str
    label: str
    draft: Draft


CANVAS_LIMIT: Final = 1_000_000


def _coordinate(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not -CANVAS_LIMIT <= value <= CANVAS_LIMIT:
        raise ValueError("Invalid card position.")
    return float(value)


SIDES: Final = ("auto", "top", "bottom", "left", "right")
LINES: Final = ("curved", "straight", "hidden")


def _choice(value: object, choices: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValueError("Invalid connector setting.")
    return value


def settings(skill: Draft, data: dict[str, object]) -> None:
    snap = data.get("snap", skill.get("snap", False))
    if not isinstance(snap, bool):
        raise ValueError("Invalid grid setting.")
    skill["snap"] = snap
    skill["lines"] = _choice(data.get("lines", skill.get("lines", "curved")), LINES)


def layout(value: object, count: int) -> list[Position]:
    if not isinstance(value, list) or len(value) != count:
        raise ValueError("The board must have one position per step.")
    result: list[Position] = []
    for point in value:
        if not isinstance(point, dict):
            raise ValueError("Invalid card position.")
        position: Position = {"x": _coordinate(point.get("x")), "y": _coordinate(point.get("y"))}
        if "incoming" in point:
            position["incoming"] = _choice(point["incoming"], SIDES)
        if "outgoing" in point:
            position["outgoing"] = _choice(point["outgoing"], SIDES)
        if "line" in point:
            position["line"] = _choice(point["line"], LINES)
        result.append(position)
    return result


def read_draft(data: dict[str, object]) -> Draft:
    draft: Draft = {**definition(data)}
    settings(draft, data)
    if data.get("layout") is not None:
        draft["layout"] = layout(data["layout"], len(draft["steps"]))
    return draft


def snapshot(skill: Draft) -> Draft:
    result: Draft = {"name": skill["name"], "description": skill["description"], "steps": skill["steps"],
                     "model_invocable": skill["model_invocable"],
                     "snap": skill.get("snap", False), "lines": skill.get("lines", "curved")}
    if "layout" in skill:
        result["layout"] = skill["layout"]
    return result


def _commit(item: object) -> Commit:
    if not isinstance(item, dict) or not isinstance(item.get("draft"), dict):
        raise ValueError("Invalid skill checkpoint.")
    if not isinstance(item.get("saved"), str) or not isinstance(item.get("label"), str):
        raise ValueError("Invalid checkpoint details.")
    return {"saved": item["saved"], "label": item["label"], "draft": read_draft(item["draft"])}


def load_history(value: object) -> list[Commit]:
    if not isinstance(value, list):
        raise ValueError("Invalid skill history.")
    return [_commit(item) for item in value]


def record(history: list[Commit], skill: Draft, label: str, *, named: bool = False) -> list[Commit]:
    draft = snapshot(skill)
    if history and history[-1]["draft"] == draft and not named:
        return history
    commit: Commit = {"saved": datetime.now(timezone.utc).isoformat(), "label": label, "draft": draft}
    return [*history, commit]


def checkpoint(history: list[Commit], skill: Draft, action: str, data: dict[str, object]) -> list[Commit]:
    label = data.get("label", "")
    if not isinstance(label, str) or len(label.strip()) > 100:
        raise ValueError("Use up to 100 characters for the checkpoint name.")
    if label.strip():
        return record(history, skill, label.strip(), named=True)
    if action == "sync":
        return record(history, skill, "Imported Python scripts")
    if data.get("draft") is True or data.get("preview") is True:
        return record(history, skill, "Draft saved")
    if "export" in data:
        return record(history, skill, "Exported copy")
    return record(history, skill, "Skill saved")
