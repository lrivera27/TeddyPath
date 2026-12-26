"""Read pre-manifest installations without publishing the obsolete Markdown layout."""
import hashlib

from .definition import Definition, Step, fields_for, instruction, slug_for
from .entry import INSTRUCTIONS, entry


def legacy_manifest(skill: Definition) -> dict[str, str]:
    slug = slug_for(skill["name"])
    steps = [fields_for(step) for step in skill["steps"]]
    bundle = {"SKILL.md": entry(skill, slug, INSTRUCTIONS)}
    for number, step in enumerate(steps, 1):
        end = "This is the final step."
        if number < len(steps):
            end = f"When complete, open [step {number + 1}](step-{number + 1}.md)."
        content = f"{_step_text(step, number)}\n\n---\n\n{end}\n"
        bundle[f"references/step-{number}.md"] = content.encode("utf-8")

    return {name: hashlib.sha256(data).hexdigest() for name, data in bundle.items()}


def _step_text(step: Step, number: int) -> str:
    fields = fields_for(step)
    parts: list[str] = []
    if "title" in fields:
        parts.append("# " + fields["title"])
    if "inputs" in fields and "script" not in fields:
        parts.append("Use " + ", ".join(fields["inputs"]) + ".")
    parts.append(instruction(step, number))
    if "output" in fields:
        source = "stdout" if "script" in fields else "the result"
        parts.append(f'Keep {source} as “{fields["output"]}”.')
    return "\n\n".join(parts)
