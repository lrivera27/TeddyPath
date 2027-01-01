"""Recover an editable copy from a generated plan. Never follow or run paths in the file."""
import tomllib

from ..skills.definition import MAX_STEPS, STEP_FIELDS, fields_for, slug_for
from ..skills.plan_skill.render import workflow_files
from ..skills.plan_skill.validation import validate
from .shared.history import Draft, read_draft


def _tools(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        raise ValueError("Expected a list of bundled tools.")
    tools: list[dict[str, object]] = []
    for tool in value:
        if not isinstance(tool, dict) or "source" not in tool:
            raise ValueError("Expected the original source of each bundled tool.")
        fields = {key: tool[key] for key in ("name", "description", "inputs", "arguments") if key in tool}
        tools.append({**fields, "script": tool["source"]})
    return tools


def _step(row: object, number: int, scoped: bool, task: bool) -> dict[str, object]:
    if not isinstance(row, dict):
        raise ValueError("Expected a step table in skill.toml.")
    result: dict[str, object] = {key: value for key, value in row.items() if key in STEP_FIELDS}
    if row.get("name") != f"Step {number}":
        result["title"] = row.get("name")
    if "source" in row:
        result["script"] = row["source"]
    if "verify" in row:
        result["verify"] = row.get("check_source")
    if "tools" in row:
        result["tools"] = _tools(row["tools"])
    text = result.get("instruction")
    if not scoped or not isinstance(text, str):
        return result

    # Strip exactly one generated card heading. The round trip below checks the complete prefix.
    body = text.partition("\n")[2]
    if task:
        del result["instruction"]
        result["python"] = body.partition("\n\n")[2].rpartition("\n\n")[0]
        return result
    result["instruction"] = body
    return result


def rebuild_board(contents: object) -> Draft:
    if not isinstance(contents, str):
        raise ValueError("Choose a generated skill.toml file.")
    try:
        plan: dict[str, object] = tomllib.loads(contents)
    except (tomllib.TOMLDecodeError, RecursionError) as error:
        raise ValueError("Cannot read skill.toml. Check the TOML syntax.") from error

    rows = plan.get("steps")
    board = plan.get("board", {})
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_STEPS or not isinstance(board, dict):
        raise ValueError("Expected a generated skill.toml with ordered steps.")
    tasks = board.get("python_tasks", [])
    if not isinstance(tasks, list) or not all(type(n) is int and 1 <= n <= len(rows) for n in tasks):
        raise ValueError("Invalid Python task numbers in skill.toml.")
    scoped = any(isinstance(row, dict) and "section" in row for row in rows)
    if not scoped and any(isinstance(row, dict) and str(row.get("instruction", "")).startswith("Section · Card ")
                          for row in rows):
        raise ValueError("This older plan lacks section headers. Open the original board or restore it from History, "
                         "then choose Save skill.")
    steps = [_step(row, n, scoped, n in tasks) for n, row in enumerate(rows, 1)]
    settings = {key: board[key] for key in ("description", "model_invocable", "layout", "snap", "lines") if key in board}
    draft = read_draft({**settings, "name": board.get("name", plan.get("name")), "steps": steps})

    # Missing headers, misplaced scripts and stale guide links must never silently flatten the graph.
    fields = [fields_for(step) for step in draft["steps"]]
    workflow = validate(fields, draft["description"])
    files = workflow_files(slug_for(draft["name"]), draft, fields, workflow)
    rendered: dict[str, object] = tomllib.loads(files["skill.toml"].decode("utf-8"))
    if rendered["steps"] != rows or rendered["inputs"] != plan.get("inputs") or (board and not scoped):
        raise ValueError("The plan is incomplete or its sections do not match the steps. "
                         "Open the original board or restore it from History, then choose Save skill.")
    return draft
