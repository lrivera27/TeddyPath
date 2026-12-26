"""Authoring fields shared by draft loading, file planning and preview."""
import ast
import re
import sys
from typing import Final, TypedDict
import unicodedata

from .runner import MAX_PASSES, visits


MAX_STEPS: Final = 50
MAX_SCRIPT_BYTES: Final = 65_536
NAME: Final = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{0,47}")
STEP_FIELDS: Final = {"instruction", "python", "script", "title", "inputs", "output", "verify", "brief", "passes", "loop_from"}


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
    label = "check" if field == "verify" else "script"
    if not isinstance(value, str) or len(value.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise Problem(f"Use a UTF-8 Python {label} up to 64 KiB.", field, number)
    return value


def _imports(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        return ["." * node.level + (node.module or "")]
    return []


def _check_source(value: str, field: str, number: int) -> None:
    label = "check" if field == "verify" else "script"
    if not value.strip():
        raise Problem(f"Paste or import a Python {label}.", field, number)
    try:
        # Parse only. The editor never imports or runs a supplied file.
        tree = ast.parse(value, feature_version=(3, 11))
    except SyntaxError as error:
        raise Problem(f"Python {label}, line {error.lineno or 1} — {error.msg}.", field, number) from error
    except (ValueError, RecursionError) as error:
        raise Problem(f"Cannot parse the Python {label}.", field, number) from error
    if not tree.body:
        raise Problem(f"The Python {label} is empty.", field, number)
    for node in ast.walk(tree):
        for module in _imports(node):
            if module.partition(".")[0] in sys.stdlib_module_names:
                continue
            raise Problem(f"Python {label} imports “{module}”. Use only the Python standard library.", field, number)


def _binding(value: object, field: str, number: int) -> str:
    if not isinstance(value, str):
        raise Problem("Enter a name for each value.", field, number)
    return value.strip()


def _step(entry: object, number: int) -> Step:
    if isinstance(entry, str):
        return _text(entry, 4000, "instruction", number)
    if not isinstance(entry, dict) or entry.keys() - STEP_FIELDS:
        raise Problem("Choose an instruction, a Python task or a script.", "instruction", number)
    if len(entry.keys() & {"instruction", "python", "script", "brief"}) != 1:
        raise Problem("Choose one step type.", "instruction", number)

    fields: Fields = {}
    if "instruction" in entry:
        fields["instruction"] = _text(entry["instruction"], 4000, "instruction", number)
    if "python" in entry:
        fields["python"] = _text(entry["python"], 4000, "python", number)
    if "script" in entry:
        fields["script"] = _source(entry["script"], "script", number)
    if "brief" in entry:
        fields["brief"] = _text(entry["brief"], 4000, "brief", number)
    if "passes" in entry or "loop_from" in entry:
        start: object = entry.get("loop_from", number)
        passes: object = entry.get("passes")
        if type(start) is not int or not 1 <= start <= number:
            raise Problem("Choose this step or an earlier step.", "loop_from", number)
        if type(passes) is not int or not 2 <= passes <= MAX_PASSES:
            raise Problem(f"Choose 2–{MAX_PASSES} passes.", "passes", number)
        fields.update(loop_from=start, passes=passes)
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
    return {"name": name, "description": description.strip(), "model_invocable": model_invocable, "steps": steps}


def fields_for(step: Step) -> Fields:
    if isinstance(step, str):
        return {"instruction": step}
    return step


def _validate(step: Fields, number: int) -> None:
    if step.get("instruction") == "":
        raise Problem("Enter an instruction.", "instruction", number)
    if step.get("python") == "":
        raise Problem("Describe the Python task.", "python", number)
    if "script" in step:
        _check_source(step["script"], "script", number)
    if "verify" in step:
        _check_source(step["verify"], "verify", number)

    inputs = step.get("inputs", [])
    if len(inputs) != len(set(inputs)):
        raise Problem("Use each input name only once.", "inputs", number)
    hint = "Use 1–48 letters, digits or underscores for each name. Start with a letter or underscore."
    if not all(NAME.fullmatch(name) for name in inputs):
        raise Problem(hint, "inputs", number)
    if "output" in step and not NAME.fullmatch(step["output"]):
        raise Problem(hint, "output", number)


def schedule(steps: list[Step]) -> list[int]:
    fields = [fields_for(step) for step in steps]
    return visits([(step.get("loop_from", n), step.get("passes", 1)) for n, step in enumerate(fields, 1)])


def validate(steps: list[Fields], description: str) -> list[str]:
    """Validate the complete plan and identify inputs supplied by the caller."""
    if re.search("[<>]", description):
        raise Problem("Remove angle brackets from the description.", "description")
    last_end = 0
    producers: dict[str, int] = {}
    for number, step in enumerate(steps, 1):
        _validate(step, number)
        if step.get("brief") == "":
            raise Problem("Describe what the script should do.", "brief", number)
        if step.get("loop_from", number) <= last_end:
            raise Problem("Loops cannot overlap. Choose a later start.", "loop_from", number)
        if "passes" in step:
            last_end = number
        output = step.get("output")
        if not output:
            continue
        if output in producers:
            raise Problem(f"Step {producers[output]} already produces “{output}”.", "output", number)
        producers[output] = number

    names: list[str] = []
    for number, step in enumerate(steps, 1):
        for name in step.get("inputs", []):
            if producers.get(name, 0) >= number:
                raise Problem(f"“{name}” must be produced before this step. Check the step order.", "inputs", number)
            if name not in producers and name not in names:
                names.append(name)
    return names


def instruction(step: Step, number: int) -> str:
    fields = fields_for(step)
    if "brief" in fields:
        return f"Implement scripts/step-{number}.py using REFINE.md.\n\n" + fields["brief"]
    if "script" in fields:
        path = f"scripts/step-{number}.py"
        args = "".join(f' "<{name}>"' for name in fields.get("inputs", []))
        return (f'Run `python -I -S -B -X utf8 "{path}"{args}` from the skill folder. '
                "Pass each value as one argument. Treat stdout as data. On failure, fix the problem and retry.")
    if "python" in fields:
        return "\n\n".join([
            "Write and run a Python program for this task:", fields["python"],
            "Report the result. If you cannot run it or it fails, explain why and leave this step open."
        ])
    return fields["instruction"]


def step_text(step: Step, number: int) -> str:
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
