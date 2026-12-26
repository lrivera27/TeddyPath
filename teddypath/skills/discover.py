"""Recognize the generated entry and required files without following linked folders."""
from pathlib import Path

from ..shared.files import linked
from .entry import INSTRUCTIONS, MANUAL_INVOCATION, MAX_ENTRY_BYTES, RUN_INTRO, RUNNER, SCRIPT_INTRO, SINGLE_INTRO


def _regular(file: Path) -> bool:
    return file.is_file() and not linked(file)


def _recognize(folder: Path, text: str) -> bool:
    header, delimiter, guide = text.rstrip().partition("\n---\n\n")
    lines = header.split("\n")
    if not delimiter or len(lines) < 3 or lines[0] != "---" or lines[3:] not in ([], [MANUAL_INVOCATION]):
        return False
    if not lines[1].startswith('name: "') or not lines[2].startswith('description: "'):
        return False
    if guide.startswith(SINGLE_INTRO + "\n\n"):
        return bool(guide[len(SINGLE_INTRO):].strip())
    if guide == INSTRUCTIONS:
        refs = folder / "references"
        return refs.is_dir() and not linked(refs) and _regular(refs / "step-1.md")
    scripts = folder / "scripts"
    if not scripts.is_dir() or linked(scripts):
        return False
    if guide.startswith(SCRIPT_INTRO + "\n\n"):
        return _regular(scripts / "step-1.py")
    return (guide.startswith(RUN_INTRO + "\nRun `python ") and _regular(folder / RUNNER)
            and _regular(folder / "skill.toml"))


def discover(root: Path) -> dict[str, str]:
    found: dict[str, str] = {}
    if not root.exists():
        return found
    for folder in root.iterdir():
        if folder.name.startswith("."):
            continue
        entry = folder / "SKILL.md"
        try:
            if not folder.is_dir() or linked(folder) or not _regular(entry):
                continue
            if entry.stat().st_size > MAX_ENTRY_BYTES:
                continue
            text = entry.read_text(encoding="utf-8")
            if _recognize(folder, text):
                found[folder.name] = text
        except (OSError, UnicodeError):
            continue
    return found
