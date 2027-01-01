"""Validate a complete plan without importing any user-provided source."""
import ast
from dataclasses import dataclass
import keyword
import re
import sys
from typing import Final

from ...runner import IDENTIFIER, Transition, instruction_tools, routing, transitions
from ...shared.python_source import checked_module
from ..definition import Fields, Problem, SectionFolder, section_folders


NAME: Final = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]{0,47}")


@dataclass(frozen=True, slots=True)
class Workflow:
    inputs: list[str]
    sections: dict[int, SectionFolder]


def _imports(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom) and node.module == "shared" and not node.level:
        return ["shared." + alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        return ["." * node.level + (node.module or "")]
    return []


def _check_source(value: str, field: str, number: int, modules: set[str], tool: str = "") -> None:
    label = {"verify": "check", "tools": f"tool {tool}"}.get(field, "script")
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
            if module in modules:
                continue
            if module.partition(".")[0] in sys.stdlib_module_names:
                continue
            raise Problem(f"Python {label} imports “{module}”. Use the standard library or bundled shared modules.", field, number)


def _check_tools(step: Fields, number: int, modules: set[str]) -> None:
    if "script" in step or "brief" in step:
        raise Problem("Attach tools to a model instruction.", "tools", number)

    try:
        instruction_tools(step["tools"], number, tuple(step.get("inputs", [])))
    except ValueError as error:
        raise Problem(str(error), "tools", number) from error

    for tool in step["tools"]:
        _check_source(tool["script"], "tools", number, modules, tool["name"])


def _validate(step: Fields, number: int, modules: set[str]) -> None:
    if step.get("instruction") == "":
        raise Problem("Enter an instruction.", "instruction", number)
    if step.get("python") == "":
        raise Problem("Describe the Python task.", "python", number)
    if "routes" in step and "script" not in step and "brief" not in step:
        raise Problem("Result routes require a Python step.", "routes", number)
    if "timeout_seconds" in step and not step.keys() & {"script", "brief", "verify", "tools"}:
        raise Problem("Timeouts require a script, tool or check.", "timeout_seconds", number)
    for source in step.get("modules", {}).values():
        _check_source(source, "modules", number, modules)
    if "script" in step:
        _check_source(step["script"], "script", number, modules)
    if "verify" in step:
        _check_source(step["verify"], "verify", number, modules)

    inputs = step.get("inputs", [])
    if len(inputs) != len(set(inputs)):
        raise Problem("Use each input name only once.", "inputs", number)
    hint = "Use 1–48 letters, digits or underscores for each name. Start with a letter or underscore."
    if not all(NAME.fullmatch(name) for name in inputs):
        raise Problem(hint, "inputs", number)
    if "output" in step and not NAME.fullmatch(step["output"]):
        raise Problem(hint, "output", number)
    if step.get("tools"):
        _check_tools(step, number, modules)


def _module_names(steps: list[Fields]) -> set[str]:
    names: set[str] = set()
    for number, step in enumerate(steps, 1):
        for name in step.get("modules", {}):
            if not IDENTIFIER.fullmatch(name) or keyword.iskeyword(name) or name.startswith("__"):
                raise Problem("Use a Python module name without .py.", "modules", number)
            if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name, re.I):
                raise Problem("Use a portable module name.", "modules", number)
            if name.lower() in names:
                raise Problem(f"Duplicate module: {name}.", "modules", number)
            names.add(name.lower())
    return {"shared." + name for step in steps for name in step.get("modules", {})}


def _reachable(links: list[Transition], omit: int = -1, start: int = 0) -> set[int]:
    pending = [start]
    seen: set[int] = set()
    while pending:
        index = pending.pop()
        if index == omit or index in seen:
            continue
        seen.add(index)
        if index == len(links):
            continue
        link = links[index]
        pending.extend(link.choices.values() or [link.following])
    return seen


def _paths(steps: list[Fields]) -> list[Transition]:
    try:
        links = transitions([routing(step) for step in steps], any("passes" in step for step in steps))
    except ValueError as error:
        raise Problem(str(error), "routes") from error
    reachable = _reachable(links)
    if len(steps) not in reachable:
        raise Problem("Add a route that finishes the skill.", "routes")
    for i in range(len(steps)):
        if i not in reachable:
            raise Problem("No route reaches this step.", "routes", i + 1)
        if len(steps) not in _reachable(links, start=i):
            raise Problem("This route cannot reach the end of the skill.", "routes", i + 1)
    return links


def validate(steps: list[Fields], description: str) -> Workflow:
    """Validate the complete plan and identify inputs supplied by the caller."""
    if re.search("[<>]", description):
        raise Problem("Remove angle brackets from the description.", "description")
    modules = _module_names(steps)
    links = _paths(steps)
    last_end = 0
    producers: dict[str, int] = {}
    for number, step in enumerate(steps, 1):
        _validate(step, number, modules)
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
            if name in producers and (producers[name] == number or number - 1 in _reachable(links, producers[name] - 1)):
                raise Problem(f"“{name}” must be produced before this step. Check the step order.", "inputs", number)
            if name not in producers and name not in names:
                names.append(name)
    return Workflow(names, section_folders(steps))
