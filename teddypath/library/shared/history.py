"""Local checkpoints contain only editable fields, never installation permissions or identity."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Final, NotRequired, TypedDict

from ...skills.definition import Definition, definition
from .alternates import AlternateText, alternate_text


class Point(TypedDict):
    x: float
    y: float
    incoming: NotRequired[str]
    outgoing: NotRequired[str]
    line: NotRequired[str]


class Position(Point):
    section: NotRequired[Point]


class Draft(Definition):
    snap: NotRequired[bool]
    lines: NotRequired[str]
    layout: NotRequired[list[Position]]
    alternates: NotRequired[list[AlternateText]]


class BoardSettings(TypedDict):
    snap: bool
    lines: str


class Commit(TypedDict):
    saved: str
    label: str
    draft: Draft


@dataclass(frozen=True, slots=True)
class Checkpoint:
    label: object
    default: str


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


def board_settings(skill: Draft, data: dict[str, object]) -> BoardSettings:
    snap = data.get("snap", skill.get("snap", False))
    if not isinstance(snap, bool):
        raise ValueError("Invalid grid setting.")
    lines = _choice(data.get("lines", skill.get("lines", "curved")), LINES)

    return {"snap": snap, "lines": lines}


def _point(value: object) -> Point:
    if not isinstance(value, dict):
        raise ValueError("Invalid card position.")
    result: Point = {"x": _coordinate(value.get("x")), "y": _coordinate(value.get("y"))}
    if "incoming" in value:
        result["incoming"] = _choice(value["incoming"], SIDES)
    if "outgoing" in value:
        result["outgoing"] = _choice(value["outgoing"], SIDES)
    if "line" in value:
        result["line"] = _choice(value["line"], LINES)
    return result


def layout(value: object, count: int) -> list[Position]:
    if not isinstance(value, list) or len(value) != count:
        raise ValueError("The board must have one position per step.")
    result: list[Position] = []
    for point in value:
        position: Position = {**_point(point)}
        if isinstance(point, dict) and "section" in point:
            position["section"] = _point(point["section"])
        result.append(position)
    return result


def read_draft(data: dict[str, object]) -> Draft:
    draft: Draft = {**definition(data)}
    draft.update(board_settings(draft, data))
    if data.get("layout") is not None:
        draft["layout"] = layout(data["layout"], len(draft["steps"]))
    alternates = alternate_text(data.get("alternates", []), draft["steps"])
    if alternates:
        draft["alternates"] = alternates
    return draft


def snapshot(skill: Draft) -> Draft:
    result: Draft = {"name": skill["name"], "description": skill["description"], "steps": skill["steps"],
                     "model_invocable": skill["model_invocable"],
                     "snap": skill.get("snap", False), "lines": skill.get("lines", "curved")}
    if "layout" in skill:
        result["layout"] = skill["layout"]
    if "alternates" in skill:
        result["alternates"] = skill["alternates"]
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


def checkpoint(history: list[Commit], skill: Draft, change: Checkpoint) -> list[Commit]:
    label = change.label
    if not isinstance(label, str) or len(label.strip()) > 100:
        raise ValueError("Use up to 100 characters for the checkpoint name.")
    if label.strip():
        return record(history, skill, label.strip(), named=True)

    return record(history, skill, change.default)
