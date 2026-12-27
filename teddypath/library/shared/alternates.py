"""Inactive editor text belongs to the local board, outside the executable step definition."""
from typing import TypedDict

from ...skills.definition import MAX_SCRIPT_BYTES, MAX_STEP_TEXT_CHARS, Step, fields_for


class AlternateText(TypedDict, total=False):
    script: str
    brief: str
    text: str


def alternate_text(value: object, steps: list[Step]) -> list[AlternateText]:
    if not isinstance(value, list) or len(value) > len(steps):
        raise ValueError("Invalid alternate step text.")

    # Appending steps from the CLI leaves the earlier cards in place.
    entries = [_entry(item, steps[i]) for i, item in enumerate(value)]
    if not any(entries):
        return []

    entries.extend({} for _ in range(len(steps) - len(entries)))
    return entries


def _entry(item: object, step: Step) -> AlternateText:
    if not isinstance(item, dict) or item.keys() - {"text", "brief", "script"}:
        raise ValueError("Invalid alternate step text.")

    fields = fields_for(step)
    active = "script" if "script" in fields else "brief" if "brief" in fields else "text"
    if active in item:
        raise ValueError("Keep the active step text in the step itself.")

    result: AlternateText = {}
    if "text" in item:
        result["text"] = _text(item["text"])
    if "brief" in item:
        result["brief"] = _text(item["brief"])
    if "script" in item:
        result["script"] = _script(item["script"])
    return result


def _text(value: object) -> str:
    if not isinstance(value, str) or len(value) > MAX_STEP_TEXT_CHARS:
        raise ValueError("Keep alternate step text within 4,000 characters.")
    return value


def _script(value: object) -> str:
    if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise ValueError("Keep alternate Python code within 64 KiB.")
    return value
