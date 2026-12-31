"""Compile one level of section guidance without adding execution steps or return addresses."""
from dataclasses import dataclass
from html import escape
import re

from ..definition import Fields
from ..entry import quote
from .validation import Workflow


@dataclass(frozen=True, slots=True)
class SectionGuides:
    index: str
    files: dict[str, bytes]


def _label(text: str) -> str:
    return re.sub(r"([\\`*_\[\]])", r"\\\1", escape(text, quote=False))


def _file(span: range) -> str:
    return f"section-{span.start + 1}.md"


def scoped_instruction(text: str, index: int, workflow: Workflow) -> str:
    if not workflow.sections:
        return text
    span = workflow.sections.get(index)
    if span is None:
        return f"Main plan · Card {index + 1}\n{text}"
    return f"Section · Card {index + 1} · [Guide](references/{_file(span)})\n{text}"


def _destination(target: int, span: range, workflow: Workflow) -> str:
    if target == len(workflow.links):
        return "Leave the section and finish the skill."
    if target in span:
        return f"Stay in this section at card {target + 1}."
    following = workflow.sections.get(target)
    if following is not None:
        return f"Leave this section and enter [the section at card {target + 1}]({_file(following)})."
    return f"Return to the [main plan](../SKILL.md) at card {target + 1}."


def _guide(steps: list[Fields], span: range, workflow: Workflow) -> bytes:
    section = steps[span.start]["section"]
    lines = [f"# {_label(section['name'])}", ""]
    if section.get("instruction"):
        lines.extend([section["instruction"], ""])
    last = steps[span.stop - 1]
    finish = "the final pass of " if "passes" in last else ""
    lines.extend([
        f"Entry is card {span.start + 1}. Follow only the current instruction in the same run.",
        "The helper runs scripts, checks and repeats. Retry a blocked step before leaving.",
        "", f"## After {finish}card {span.stop} succeeds", "",
    ])
    exit_link = workflow.links[span.stop - 1]
    for result, target in exit_link.choices.items():
        lines.append(f"- {_label(quote(result))} → {_destination(target, span, workflow)}")
    if not exit_link.choices:
        lines.append(_destination(exit_link.following, span, workflow))
    return ("\n".join(lines) + "\n").encode("utf-8")


def section_guides(steps: list[Fields], workflow: Workflow) -> SectionGuides:
    files: dict[str, bytes] = {}
    links = [
        "", "", "## Sections", "",
        "Open only the guide shown by the helper, once on entry. Stop if it is missing.",
        "Apply it until the guide changes, the main plan resumes or the run finishes.",
        "Keep the same run directory. Script-only sections run automatically.", "",
    ]
    for span in dict.fromkeys(workflow.sections.values()):
        path = "references/" + _file(span)
        name = steps[span.start]["section"]["name"]
        links.append(f"- [{_label(name)}]({path})")
        files[path] = _guide(steps, span, workflow)
    return SectionGuides("\n".join(links), files)
