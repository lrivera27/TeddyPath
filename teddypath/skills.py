"""Plan the exact files used by preview, installation and discovery."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory
from typing import Final, Iterator, TypedDict
import unicodedata


class PythonStep(TypedDict):
    python: str


Step = str | PythonStep


class Definition(TypedDict):
    name: str
    description: str
    steps: list[Step]


@dataclass(frozen=True)
class Plan:
    slug: str
    files: dict[str, bytes]


INSTRUCTIONS: Final = (
    "Read [step 1](references/step-1.md) and follow it.\n"
    "Open only the current step. Wait for required answers and resolve failures before following the next link.\n"
    "Resolve each link relative to the file containing it."
)


def _text(value: object, limit: int) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise ValueError(f"Enter 1–{limit} characters.")
    return value.strip()


def definition(data: dict[str, object]) -> Definition:
    name = _text(data.get("name"), 80)
    description = data.get("description", "")
    if not isinstance(description, str) or len(description) > 1024 or re.search("[<>]", description):
        raise ValueError("Invalid skill description.")
    entries = data.get("steps")
    if not isinstance(entries, list) or not 1 <= len(entries) <= 50:
        raise ValueError("Provide 1–50 steps.")
    steps: list[Step] = []
    for entry in entries:
        if isinstance(entry, dict) and entry.keys() == {"python"}:
            steps.append({"python": _text(entry["python"], 4000)})
            continue
        steps.append(_text(entry, 4000))
    return {"name": name, "description": description.strip(), "steps": steps}


def instruction(step: Step) -> str:
    if isinstance(step, str):
        return step
    return "\n\n".join([
        "Write and run a Python program for this task:", step["python"],
        "Report the result. If you cannot run it or it fails, explain why and leave this step open."
    ])


def build(skill: Definition) -> Plan:
    normalized = unicodedata.normalize("NFKD", skill["name"])
    plain = "".join(c for c in normalized if not unicodedata.category(c).startswith("M"))
    slug = re.sub("[^a-z0-9]+", "-", plain.lower())[:64].strip("-")
    if not slug or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", slug):
        raise ValueError("Choose a non-reserved skill name containing letters or numbers.")
    purpose = skill.get("description") or f"Use when the user asks for the {slug} skill."
    entry = "\n".join(["---", "name: " + json.dumps(slug),
                       "description: " + json.dumps(purpose, ensure_ascii=False), "---", "", INSTRUCTIONS, ""])
    files = {"SKILL.md": entry.encode()}
    for number, step in enumerate(skill["steps"], 1):
        end = "This is the final step."
        if number < len(skill["steps"]):
            end = f"When complete, open [step {number + 1}](step-{number + 1}.md)."
        files[f"references/step-{number}.md"] = f"{instruction(step)}\n\n---\n\n{end}\n".encode()
    return Plan(slug, files)


def linked(path: Path) -> bool:
    if path.is_symlink():
        return True
    return bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def discover(root: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    if not root.exists():
        return found
    for folder in root.iterdir():
        if folder.name.startswith("."):
            continue
        entry = folder / "SKILL.md"
        refs = folder / "references"
        first = refs / "step-1.md"
        try:
            if not folder.is_dir() or linked(folder) or not refs.is_dir() or linked(refs):
                continue
            if not first.is_file() or linked(first) or not entry.is_file() or linked(entry):
                continue
            if entry.stat().st_size > 8192:
                continue
            text = entry.read_text(encoding="utf-8")
            lines = text.rstrip().split("\n", 5)
            if (len(lines) == 6 and lines[0] == "---" and lines[1].startswith('name: "')
                    and lines[2].startswith('description: "') and lines[3:] == ["---", "", INSTRUCTIONS]):
                found[folder.name] = text
        except (OSError, UnicodeError):
            continue
    return found


def _matches(folder: Path, plan: Plan | None) -> bool:
    if plan is None or linked(folder) or not folder.is_dir():
        return False
    refs = folder / "references"
    if not refs.is_dir() or linked(refs) or len(list(folder.iterdir())) != 2:
        return False
    if len(list(refs.iterdir())) != len(plan.files) - 1:
        return False
    for relative, data in plan.files.items():
        path = folder / relative
        if not path.is_file() or linked(path) or path.read_bytes() != data:
            return False
    return True


@contextmanager
def installation(root: Path, plan: Plan, previous: Plan | None) -> Iterator[None]:
    """Keep the old folder until both the files and the draft have been saved."""
    destination = root / plan.slug
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".stage-") as temp:
        stage = Path(temp)
        (stage / "references").mkdir()
        for relative, data in plan.files.items():
            (stage / relative).write_bytes(data)
        if not _matches(stage, plan):
            raise ValueError("Could not verify the new skill.")
        backup = stage.with_name(".previous-" + stage.name)
        if destination.exists() or destination.is_symlink():
            if not _matches(destination, previous):
                raise ValueError("Folder already exists or has external edits. Nothing was replaced.")
            destination.rename(backup)
        try:
            if backup.exists() and not _matches(backup, previous):
                raise ValueError("Files changed during save.")
            stage.rename(destination)
            try:
                yield
            except BaseException:
                destination.rename(stage)
                raise
        except BaseException:
            if backup.exists():
                backup.rename(destination)
            raise
        if backup.exists():
            shutil.rmtree(backup)
