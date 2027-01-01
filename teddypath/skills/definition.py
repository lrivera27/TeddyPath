"""Authoring fields shared by draft loading, file planning and preview."""
from dataclasses import dataclass
import re
from typing import Final, NotRequired, Sequence, TypedDict
import unicodedata

from ..runner import MAX_PASSES, routing, timeout_seconds, visits


MAX_STEPS: Final = 50
MAX_SCRIPT_BYTES: Final = 65_536
MAX_STEP_TEXT_CHARS: Final = 4_000
STEP_FIELDS: Final = {
    "instruction", "python", "script", "title", "inputs", "output", "verify", "brief", "passes", "loop_from",
    "id", "next_step", "routes", "timeout_seconds", "modules", "section", "tools",
}
TOOL_FIELDS: Final = {"name", "description", "inputs", "arguments", "script"}


class ToolFields(TypedDict):
    name: str
    description: str
    script: str
    inputs: NotRequired[list[str]]
    arguments: NotRequired[list[str]]


class Section(TypedDict):
    name: str
    count: int
    instruction: NotRequired[str]
    object_instruction: NotRequired[bool]


class Fields(TypedDict, total=False):
    instruction: str
    python: str
    script: str
    brief: str
    passes: int
    loop_from: int
    title: str
    inputs: list[str]
    output: str
    verify: str
    id: str
    next_step: str
    routes: dict[str, str]
    timeout_seconds: int
    modules: dict[str, str]
    section: Section
    tools: list[ToolFields]


# Keep the original plain instruction and {"python": task} drafts intact.
Step = str | Fields


class Definition(TypedDict):
    name: str
    description: str
    model_invocable: bool
    steps: list[Step]


class Problem(ValueError):
    def __init__(self, message: str, field: str, step: int | None = None) -> None:
        self.field = field
        self.step = step
        super().__init__(f"Step {step}: {message}" if step is not None else message)


def slug_for(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name)
    plain = "".join(c for c in normalized if not unicodedata.category(c).startswith("M"))
    slug = re.sub("[^a-z0-9]+", "-", plain.lower())[:64].strip("-")
    if not slug or re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", slug):
        raise Problem("Choose a non-reserved skill name containing letters or numbers.", "name")
    return slug


def _text(value: object, limit: int, field: str, number: int | None = None) -> str:
    minimum = 1 if field in ("name", "title") else 0
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= limit:
        label = {"name": "a skill name", "title": "a title", "python": "a Python task"}.get(field, "an instruction")
        raise Problem(f"Enter {label} (1–{limit} characters).", field, number)
    return value.strip()


def _source(value: object, field: str, number: int) -> str:
    label = {"verify": "check", "tools": "tool"}.get(field, "script")
    if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise Problem(f"Use a UTF-8 Python {label} up to 64 KiB.", field, number)
    return value


class Loop(TypedDict):
    loop_from: int
    passes: int


def _loop(entry: dict[str, object], number: int) -> Loop:
    start = entry.get("loop_from", number)
    passes = entry.get("passes")
    if type(start) is not int or not 1 <= start <= number:
        raise Problem("Choose this step or an earlier step.", "loop_from", number)

    if type(passes) is not int or not 2 <= passes <= MAX_PASSES:
        raise Problem(f"Choose 2–{MAX_PASSES} passes.", "passes", number)

    return {"loop_from": start, "passes": passes}


def _binding(value: object, field: str, number: int) -> str:
    if not isinstance(value, str):
        raise Problem("Enter a name for each value.", field, number)
    return value.strip()


def _section(value: object, number: int) -> Section:
    if not isinstance(value, dict) or value.keys() - {"name", "count", "instruction", "object_instruction"}:
        raise Problem("Provide a section name and step count.", "section-name", number)
    name: object = value.get("name")
    count: object = value.get("count")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80 or not name.strip().isprintable():
        raise Problem("Enter a section name on one line (1–80 characters).", "section-name", number)
    if type(count) is not int or not 1 <= count <= MAX_STEPS:
        raise Problem("A section needs at least one step.", "section-name", number)
    section: Section = {"name": name.strip(), "count": count}
    if "instruction" in value:
        section["instruction"] = _text(value["instruction"], MAX_STEP_TEXT_CHARS, "section-instruction", number)
    if not isinstance(value.get("object_instruction", False), bool):
        raise Problem("Invalid original instruction format.", "section-name", number)
    if value.get("object_instruction"):
        section["object_instruction"] = True
    return section


@dataclass(frozen=True, slots=True)
class SectionFolder:
    start: int
    path: str


def section_folders(steps: Sequence[Step]) -> dict[int, SectionFolder]:
    """Group files by the header on the first card. Never change the graph or its IDs."""
    scopes: dict[int, SectionFolder] = {}
    names: set[str] = set()
    for index, step in enumerate(steps):
        if isinstance(step, str) or "section" not in step:
            continue
        section = step["section"]
        span = range(index, index + section["count"])
        if index in scopes or span.stop > len(steps):
            raise Problem("Sections cannot overlap or extend past the last step.", "section-name", index + 1)
        name = section["name"].casefold()
        if name in names:
            raise Problem("Choose a different name for each section.", "section-name", index + 1)
        names.add(name)
        # The global card number disambiguates names with identical or empty ASCII slugs.
        slug = slug_for(f"{index + 1:02d} {section['name']}")
        if len(slug) == 2:
            slug += "-section"
        scopes.update(dict.fromkeys(span, SectionFolder(index, f"scripts/{slug}")))
    return scopes


def script_folder(folders: dict[int, SectionFolder], index: int) -> str:
    return folders[index].path if index in folders else "scripts"


def _tool_bindings(value: object, number: int) -> list[str]:
    if not isinstance(value, list):
        raise Problem("Supply a list of names for tool inputs and arguments.", "tools", number)
    return [_binding(item, "tools", number) for item in value]


def tool_fields(value: object, number: int) -> list[ToolFields]:
    """Preserve unfinished tools in drafts without giving them a file path."""
    if not isinstance(value, list):
        raise Problem("Supply a list of tools.", "tools", number)

    tools: list[ToolFields] = []
    for item in value:
        if not isinstance(item, dict) or item.keys() - TOOL_FIELDS:
            raise Problem("Use name, description, script, inputs and arguments for a tool.", "tools", number)
        name: object = item.get("name", "")
        description: object = item.get("description", "")
        if not isinstance(name, str) or len(name.strip()) > 48:
            raise Problem("Use up to 48 characters for a tool name.", "tools", number)
        if not isinstance(description, str) or len(description) > 1024:
            raise Problem("Use up to 1,024 characters for a tool description.", "tools", number)

        tool: ToolFields = {"name": name.strip(), "description": description.strip(),
                            "script": _source(item.get("script", ""), "tools", number)}
        if "inputs" in item:
            tool["inputs"] = _tool_bindings(item["inputs"], number)
        if "arguments" in item:
            tool["arguments"] = _tool_bindings(item["arguments"], number)
        tools.append(tool)
    return tools


def _options(entry: dict[str, object], number: int) -> Fields:
    fields: Fields = {}
    if "section" in entry:
        fields["section"] = _section(entry["section"], number)
    try:
        route = routing(entry)
    except ValueError as error:
        raise Problem(str(error), "routes", number) from error
    try:
        if "timeout_seconds" in entry:
            fields["timeout_seconds"] = timeout_seconds(entry["timeout_seconds"])
    except ValueError as error:
        raise Problem(str(error), "timeout_seconds", number) from error
    if route.label:
        fields["id"] = route.label
    if route.jump:
        fields["next_step"] = route.jump
    if route.routes:
        fields["routes"] = route.routes
    modules = entry.get("modules", {})
    if not isinstance(modules, dict) or not all(isinstance(name, str) for name in modules):
        raise Problem("Supply named Python modules.", "modules", number)
    if modules:
        fields["modules"] = {name: _source(source, "modules", number) for name, source in modules.items()}
    tools = tool_fields(entry.get("tools", []), number)
    if tools:
        fields["tools"] = tools
    return fields


def _step(entry: object, number: int) -> Step:
    if isinstance(entry, str):
        return _text(entry, MAX_STEP_TEXT_CHARS, "instruction", number)
    if not isinstance(entry, dict) or entry.keys() - STEP_FIELDS:
        raise Problem("Choose an instruction, a Python task or a script.", "instruction", number)
    if len(entry.keys() & {"instruction", "python", "script", "brief"}) != 1:
        raise Problem("Choose one step type.", "instruction", number)

    fields = _options(entry, number)
    if "instruction" in entry:
        fields["instruction"] = _text(entry["instruction"], MAX_STEP_TEXT_CHARS, "instruction", number)
    if "python" in entry:
        fields["python"] = _text(entry["python"], MAX_STEP_TEXT_CHARS, "python", number)
    if "script" in entry:
        fields["script"] = _source(entry["script"], "script", number)
    if "brief" in entry:
        fields["brief"] = _text(entry["brief"], MAX_STEP_TEXT_CHARS, "brief", number)
    if "passes" in entry or "loop_from" in entry:
        fields.update(_loop(entry, number))
    if "title" in entry:
        fields["title"] = _text(entry["title"], 80, "title", number)
    if "verify" in entry:
        fields["verify"] = _source(entry["verify"], "verify", number)
    if "output" in entry:
        fields["output"] = _binding(entry["output"], "output", number)
    inputs: object = entry.get("inputs", [])
    if not isinstance(inputs, list):
        raise Problem("Provide a list of input names.", "inputs", number)
    names = [_binding(name, "inputs", number) for name in inputs]
    if names:
        fields["inputs"] = names
    return fields


def definition(data: dict[str, object]) -> Definition:
    """Read a bounded, typed draft. It may still contain unfinished steps."""
    name = _text(data.get("name"), 80, "name")
    description = data.get("description", "")
    if not isinstance(description, str) or len(description) > 1024:
        raise Problem("Use up to 1,024 characters in the description.", "description")
    model_invocable = data.get("model_invocable", True)
    if not isinstance(model_invocable, bool):
        raise Problem("Choose who can start the skill.", "model_invocable")
    entries = data.get("steps")
    if not isinstance(entries, list) or not 1 <= len(entries) <= MAX_STEPS:
        raise Problem(f"Provide 1–{MAX_STEPS} steps.", "steps")
    steps = [_step(entry, number) for number, entry in enumerate(entries, 1)]
    section_folders(steps)
    return {"name": name, "description": description.strip(), "model_invocable": model_invocable, "steps": steps}


def fields_for(step: Step) -> Fields:
    if isinstance(step, str):
        return {"instruction": step}
    return step


def schedule(steps: list[Step]) -> list[int]:
    fields = [fields_for(step) for step in steps]
    return visits([(step.get("loop_from", n), step.get("passes", 1)) for n, step in enumerate(fields, 1)])


def instruction(step: Step, number: int, folder: str = "scripts") -> str:
    fields = fields_for(step)
    if "brief" in fields:
        guide = "REFINE.md" if folder == "scripts" else f"{folder}/REFINE.md"
        return f"Implement {folder}/step-{number}.py using {guide}.\n\n" + fields["brief"]
    if "script" in fields:
        path = f"{folder}/step-{number}.py"
        args = "".join(f' "<{name}>"' for name in fields.get("inputs", []))
        return (f'Run `python -I -S -B -X utf8 "{path}"{args}` from the skill folder. '
                "Pass each value as one argument. Treat stdout as data. On failure, fix the problem and retry.")
    if "python" in fields:
        return "\n\n".join([
            "Write and run a Python program for this task:", fields["python"],
            "Report the result. If you cannot run it or it fails, explain why and leave this step open."
        ])
    return fields["instruction"]
