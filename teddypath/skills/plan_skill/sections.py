"""Collect guidance next to each section's files without changing execution."""
from dataclasses import dataclass
from html import escape
import re

from ..definition import Fields, Section
from .validation import Workflow


@dataclass(frozen=True, slots=True)
class SectionGuides:
    index: str
    files: dict[str, bytes]


def section_label(text: str) -> str:
    return re.sub(r"([\\`*_\[\]])", r"\\\1", escape(text, quote=False))


def scoped_instruction(text: str, index: int, workflow: Workflow) -> str:
    if not workflow.sections:
        return text
    folder = workflow.sections.get(index)
    if folder is None:
        return f"Main plan · Card {index + 1}\n{text}"
    return f"Section · Card {index + 1} · [Guide]({folder.path}/GUIDE.md)\n{text}"


def _guide(section: Section) -> bytes:
    lines = [f"# {section_label(section['name'])}", ""]
    if section.get("instruction"):
        lines.extend([section["instruction"], ""])
    lines.extend([
        "Apply this guidance only to steps that link here. Keep the same run directory.",
        "Follow the helper’s next step, including retries, another section or the [main plan](../../SKILL.md).",
    ])
    return ("\n".join(lines) + "\n").encode("utf-8")


def section_guides(steps: list[Fields], workflow: Workflow) -> SectionGuides:
    files: dict[str, bytes] = {}
    links = [
        "", "", "## Sections", "",
        "Use only the guide linked by the current instruction. Stop if it is missing.",
        "Follow the helper across folders in the same run. Scripts run automatically.", "",
    ]
    for folder in dict.fromkeys(workflow.sections.values()):
        path = folder.path + "/GUIDE.md"
        section = steps[folder.start]["section"]
        links.append(f"- [{section_label(section['name'])}]({path})")
        files[path] = _guide(section)
    return SectionGuides("\n".join(links), files)
