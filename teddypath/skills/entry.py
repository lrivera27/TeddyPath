"""Entry format shared by generated skills and library discovery."""
import json
from typing import Final

from .definition import Definition


INSTRUCTIONS: Final = (
    "Read [step 1](references/step-1.md) and follow it.\n"
    "Open only the current step. Wait for required answers and resolve failures before following the next link.\n"
    "Resolve each link relative to the file containing it."
)
SINGLE_INTRO: Final = "Complete this step. Stop on missing input or failure."
SCRIPT_INTRO: Final = "Use Python 3.11+ and return the result."
RUN_INTRO: Final = "Use the bundled runner from this skill folder (Python 3.11+)."
RUNNER: Final = "scripts/run.py"
MANUAL_INVOCATION: Final = "disable-model-invocation: true"
MAX_ENTRY_BYTES: Final = 8192


def quote(value: object) -> str:
    # JSON basic strings and lists of strings are valid TOML. Escape DEL as well.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def entry(skill: Definition, slug: str, guide: str) -> bytes:
    purpose = skill["description"] or f"Use when the user asks for the {slug} skill."
    header = ["---", "name: " + quote(slug), "description: " + quote(purpose)]
    if not skill["model_invocable"]:
        header.append(MANUAL_INVOCATION)
    entry = "\n".join([*header, "---", "", guide, ""])
    return entry.encode("utf-8")
