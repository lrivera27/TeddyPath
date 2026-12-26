"""Validate a complete plan without importing any user-provided source."""
import ast
import re
import sys
from typing import Final

from ...shared.python_source import checked_module
from ..definition import Fields, Problem


NAME: Final = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{0,47}")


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
        tree = checked_module(value, f"step-{number}-{label}.py")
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
