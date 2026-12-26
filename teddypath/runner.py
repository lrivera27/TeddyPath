"""Sequence a trusted skill's ordinary Python scripts with Python 3.11+."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from typing import Final, TypedDict


ROOT: Final = Path(__file__).resolve().parents[1]
SCRIPT_TIMEOUT_SECONDS: Final = 30


def profile() -> Path:
    base = os.environ.get("LOCALAPPDATA")
    parent = Path(base) if base else Path.home() / ".local" / "share"
    return parent / "TeddyPath"


def paths_directory() -> Path:
    return profile() / "paths"


def _config_file() -> Path:
    folder = os.path.normcase(str(ROOT))
    key = hashlib.sha256(folder.encode("utf-8")).hexdigest()
    return paths_directory() / f"{key}.json"


@dataclass(frozen=True)
class Step:
    name: str
    inputs: tuple[str, ...]
    output: str | None
    instruction: str | None
    execute: str | None
    verify: str | None


@dataclass(frozen=True)
class Plan:
    identity: str
    inputs: tuple[str, ...]
    steps: tuple[Step, ...]


class State(TypedDict):
    plan: str
    index: int
    values: dict[str, str]


@dataclass(frozen=True)
class Blocked:
    reason: str


@dataclass(frozen=True)
class Completed:
    state: State
    result: str
    stdout: bytes | None


def _names(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(name, str) and name for name in value):
        raise ValueError("Expected a list of input names in skill.toml.")
    return tuple(value)


def _field(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing or invalid {key} in skill.toml.")
    return value


def _step(data: object) -> Step:
    if not isinstance(data, dict) or data.get("mode") not in ("python", "model"):
        raise ValueError("Expected a model or Python step in skill.toml.")
    model = data["mode"] == "model"
    return Step(
        _field(data, "name"), _names(data.get("inputs", [])),
        _field(data, "output") if "output" in data else None,
        _field(data, "instruction") if model else None,
        None if model else _field(data, "execute"),
        _field(data, "verify") if "verify" in data else None,
    )


MAX_PASSES: Final = 100


def visits(loops: list[tuple[int, int]]) -> list[int]:
    """Expand disjoint, one-based loop ranges into zero-based progress slots."""
    order: list[int] = []
    last_end = 0
    for end, (start, passes) in enumerate(loops, 1):
        if not last_end < start <= end or not 1 <= passes <= MAX_PASSES:
            raise ValueError(f"Invalid or overlapping loop at step {end}.")
        order.append(end - 1)
        if passes == 1:
            continue
        order.extend(list(range(start - 1, end)) * (passes - 1))
        last_end = end
    return order


def _loop(data: object, number: int) -> tuple[int, int]:
    if not isinstance(data, dict):
        raise ValueError("Expected a step in skill.toml.")
    start: object = data.get("loop_from", number)
    passes: object = data.get("passes", 1)
    if type(start) is not int or type(passes) is not int:
        raise ValueError("Expected integer loop settings.")
    return start, passes


def _plan() -> Plan:
    raw = (ROOT / "skill.toml").read_bytes()
    data: dict[str, object] = tomllib.loads(raw.decode("utf-8"))
    steps = data.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("Missing steps in skill.toml.")
    order = visits([_loop(item, n) for n, item in enumerate(steps, 1)])
    operations = list(map(_step, steps))
    return Plan(hashlib.sha256(raw).hexdigest(), _names(data.get("inputs", [])), tuple(operations[i] for i in order))


def _path(name: str) -> Path | Blocked:
    path = ROOT / name
    if Path(name).parent != Path("scripts") or path.suffix != ".py" or not path.is_file():
        return Blocked(f"Missing or invalid script: {name}")
    if path.resolve().parent != ROOT / "scripts" or path.is_symlink():
        return Blocked(f"Expected a file inside scripts: {name}")
    return path


def _script(path: Path, arguments: list[str], stdin: str) -> bytes | Blocked:
    try:
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(path), *arguments],
            input=stdin.encode("utf-8"), capture_output=True,
            timeout=SCRIPT_TIMEOUT_SECONDS, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return Blocked(f"{path.name} timed out after {SCRIPT_TIMEOUT_SECONDS} seconds.")
    except (OSError, ValueError) as error:
        return Blocked(f"{path.name}: {error}")
    if process.returncode:
        error_text = process.stderr.strip() or process.stdout.strip()
        message = error_text.decode("utf-8", errors="replace") or f"Exited with status {process.returncode}."
        return Blocked(f"{path.name}: {message}")
    return process.stdout


class RunScript:
    def Execute(self, path: Path, arguments: list[str]) -> bytes | Blocked:
        return _script(path, arguments, "")


class VerifyStep:
    def Execute(self, path: Path, arguments: list[str], result: str) -> Blocked | None:
        output = _script(path, arguments, result)
        if isinstance(output, Blocked):
            return output
        return None


class SaveProgress:
    def Execute(self, file: Path, state: State, step: Step, result: str, stdout: bytes | None) -> Completed | Blocked:
        advanced = self._advance(state, step, result)
        failure = self._save(file, advanced)
        if failure is not None:
            return failure
        return Completed(advanced, result, stdout)

    def _advance(self, state: State, step: Step, result: str) -> State:
        values = state["values"].copy()
        if step.output is not None:
            values[step.output] = result
        return {"index": state["index"] + 1, "plan": state["plan"], "values": values}

    def _save(self, file: Path, state: State) -> Blocked | None:
        try:
            with tempfile.TemporaryDirectory(dir=file.parent) as temp:
                update = Path(temp) / "state.json"
                update.write_text(json.dumps(state), encoding="utf-8")
                update.replace(file)
        except OSError as error:
            return Blocked(f"Could not save progress: {error}")
        return None


@dataclass(frozen=True)
class AdvanceStepOrchestrator:
    run_script: RunScript
    verify_step: VerifyStep
    save_progress: SaveProgress

    def Orchestrate(self, file: Path, state: State, step: Step, answer: str) -> Completed | Blocked:
        missing = [name for name in step.inputs if name not in state["values"]]
        if missing:
            return Blocked("Missing input: " + ", ".join(missing))
        if step.instruction and step.output and not answer.strip():
            return Blocked(f'Supply "{step.output}=<value>" to next.')

        script = _path(step.execute) if step.execute is not None else None
        if isinstance(script, Blocked):
            return script
        verifier = _path(step.verify) if step.verify is not None else None
        if isinstance(verifier, Blocked):
            return verifier

        arguments = [state["values"][key] for key in step.inputs]
        stdout = self.run_script.Execute(script, arguments) if script is not None else None
        if isinstance(stdout, Blocked):
            return stdout
        result = answer if stdout is None else stdout.decode("utf-8").rstrip("\r\n")
        if step.output and not result.strip():
            return Blocked(f"Expected a value for {step.output}.")

        failure = self.verify_step.Execute(verifier, arguments, result) if verifier is not None else None
        if failure is not None:
            return failure
        return self.save_progress.Execute(file, state, step, result, stdout)


def _arguments(pairs: list[str], allowed: set[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for pair in pairs:
        name, separator, value = pair.partition("=")
        if not separator or name not in allowed or name in values or not value.strip():
            expected = ", ".join(sorted(allowed)) or "none"
            raise ValueError(f"Pass each requested name=value once. Expected: {expected}. "
                             "To change an earlier input, start a new run.")
        values[name] = value
    return values


def _paths(plan: Plan) -> dict[str, str]:
    file = _config_file()
    if not file.exists():
        return {}
    data: object = json.loads(file.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(f"Expected named paths in {file}.")
    paths: dict[str, str] = {}
    for name in plan.inputs:
        if name not in data:
            continue
        value: object = data[name]
        if not isinstance(value, str) or not Path(value).is_absolute():
            raise ValueError(f"Expected an absolute path for {name} in {file}.")
        paths[name] = value
    return paths


def _configure(plan: Plan, pairs: list[str], clear: bool) -> None:
    file = _config_file()
    if clear and pairs:
        raise ValueError("Use --clear without path assignments.")
    if clear:
        file.unlink(missing_ok=True)
    paths = _paths(plan)
    if pairs:
        changes = _arguments(pairs, set(plan.inputs))
        paths.update({name: os.path.abspath(value) for name, value in changes.items()})
        file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(dir=file.parent) as temp:
            update = Path(temp) / "paths.json"
            update.write_text(json.dumps(paths, indent=2), encoding="utf-8")
            update.replace(file)
    print(json.dumps({"file": str(file), "paths": paths, "missing": [n for n in plan.inputs if n not in paths]}))


def _state_file(directory: Path) -> Path:
    file = directory.resolve() / "state.json"
    if file.is_relative_to(ROOT) or file.is_symlink():
        raise ValueError("Use a run directory outside the skill and a regular state file.")
    return file


def _start(plan: Plan, directory: Path | None, pairs: list[str]) -> tuple[Path, State]:
    supplied = _arguments(pairs, set(plan.inputs))
    values = {**_paths(plan), **supplied} if len(supplied) < len(plan.inputs) else supplied
    missing = [name for name in plan.inputs if name not in values]
    if missing:
        raise ValueError("Retry start with " + " ".join(f'"{name}=<value>"' for name in missing))
    file = _state_file(directory or Path(tempfile.mkdtemp(prefix="skill-run-")))
    state: State = {"plan": plan.identity, "index": 0, "values": values}
    with file.open("x", encoding="utf-8") as initial:
        initial.write(json.dumps(state))
    return file, state


def _editable_inputs(plan: Plan, index: int) -> set[str]:
    if index == len(plan.steps):
        return set()
    consumed = {key for previous in plan.steps[:index] for key in previous.inputs}
    return set(plan.inputs).intersection(plan.steps[index].inputs) - consumed


def _answer_name(plan: Plan, index: int) -> str | None:
    if index >= len(plan.steps):
        return None
    step = plan.steps[index]
    if step.instruction is None:
        return None
    if step.output:
        return step.output
    if step.verify or _needs_previous(plan, index):
        return "@result"
    return None


def _needs_previous(plan: Plan, index: int) -> bool:
    if index + 1 >= len(plan.steps) or plan.steps[index].output:
        return False
    following = plan.steps[index + 1]
    return following.instruction is not None and not following.inputs


def _resume(file: Path, plan: Plan, pairs: list[str]) -> tuple[State, str]:
    state: object = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or state.get("plan") != plan.identity:
        raise ValueError("This run belongs to a different plan. Start a new run.")
    index: object = state.get("index")
    values: object = state.get("values")
    if type(index) is not int or not 0 <= index <= len(plan.steps) or not isinstance(values, dict):
        raise ValueError("Invalid run progress.")
    expected = set(plan.inputs) | {s.output for s in plan.steps[:index] if s.output is not None}
    if values.keys() != expected or not all(isinstance(v, str) and v.strip() for v in values.values()):
        raise ValueError("Invalid saved values.")

    answer = _answer_name(plan, index)
    editable = _editable_inputs(plan, index)
    supplied = _arguments(pairs, editable | ({answer} if answer else set()))
    response = supplied.pop(answer, "") if answer else ""
    if answer == "@result" and not response:
        raise ValueError('Supply "@result=<value>" to next.')
    return {"plan": plan.identity, "index": index, "values": {**values, **supplied}}, response


def _show(step: Step, state: State, previous: str, answer: str | None, directory: Path) -> None:
    print(f"Run directory: {directory}")
    print(f'{state["index"] + 1}. {step.name}\n{step.instruction}')
    for name in step.inputs:
        print(name + " = " + json.dumps(state["values"][name], ensure_ascii=False))
    if not step.inputs and previous:
        print("Previous result = " + json.dumps(previous, ensure_ascii=False))
    result = f' "{answer}=<value>"' if answer else ""
    print(f'When complete, run: python -I -S -B -X utf8 scripts/run.py next "{directory}"{result}')


def run(plan: Plan, file: Path, state: State, answer: str, starting: bool,
        advance_step_orchestrator: AdvanceStepOrchestrator) -> None:
    previous = ""
    while state["index"] < len(plan.steps):
        step = plan.steps[state["index"]]
        if step.instruction is not None and starting:
            _show(step, state, previous, _answer_name(plan, state["index"]), file.parent)
            return
        completed = advance_step_orchestrator.Orchestrate(file, state, step, answer)
        if isinstance(completed, Blocked):
            options = sorted(_editable_inputs(plan, state["index"]))
            arguments = " ".join(f'"{name}=<value>"' for name in options)
            hint = f"\nOptional corrections on next: {arguments}" if arguments else ""
            sys.exit(f"BLOCKED: {step.name} — {completed.reason}{hint}\nRun directory: {file.parent}")
        previous = completed.result if _needs_previous(plan, state["index"]) else ""
        state = completed.state
        if state["index"] == len(plan.steps) and completed.stdout is not None:
            sys.stdout.buffer.write(completed.stdout)
            return
        starting = True
        answer = ""
    print("DONE")


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    config = commands.add_parser("config", help="Show or save local input paths for this skill folder.")
    config.add_argument("--clear", action="store_true", help="Forget this folder's saved paths.")
    config.add_argument("values", nargs="*", metavar="name=path")
    start = commands.add_parser("start")
    start.add_argument("--directory", type=Path)
    start.add_argument("values", nargs="*")
    follow = commands.add_parser("next")
    follow.add_argument("directory", type=Path)
    follow.add_argument("values", nargs="*")
    args = parser.parse_args()
    try:
        plan = _plan()
        if args.action == "config":
            _configure(plan, args.values, args.clear)
            return
        answer = ""
        if args.action == "start":
            file, state = _start(plan, args.directory, args.values)
        else:
            file = _state_file(args.directory)
            state, answer = _resume(file, plan, args.values)
        run(plan, file, state, answer, args.action == "start",
            AdvanceStepOrchestrator(RunScript(), VerifyStep(), SaveProgress()))
    except (OSError, KeyError, ValueError) as error:
        sys.exit(f"BLOCKED: {error}")


if __name__ == "__main__":
    main()
