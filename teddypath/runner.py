"""Sequence a trusted skill's ordinary Python scripts with Python 3.11+."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
from io import TextIOWrapper
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from typing import Final, Generic, Iterator, NotRequired, TypeAlias, TypedDict, TypeVar
from uuid import uuid4


ROOT: Final = Path(__file__).resolve().parents[1]
SCRIPT_STATE: Final = "script-state"
MAX_PASSES: Final = 100
MAX_AUTO_STEPS: Final = 100
MAX_MOCK_BYTES: Final = 1_048_576
MAX_TRACE_BYTES: Final = 4 * MAX_MOCK_BYTES
CANCEL_POLL_SECONDS: Final = 0.2
MAX_TIMEOUT_SECONDS: Final = 86_400
IDENTIFIER: Final = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]{0,47}")

# A copied runner has no TeddyPath package to import these contracts from.
_Output = TypeVar("_Output", covariant=True)


@dataclass(frozen=True)
class Success(Generic[_Output]):
    value: _Output


@dataclass(frozen=True, slots=True)
class Failure:
    reason: str


Result: TypeAlias = Success[_Output] | Failure


@dataclass(frozen=True, slots=True)
class Step:
    number: int
    name: str
    inputs: tuple[str, ...]
    output: str | None
    instruction: str | None
    execute: str | None
    verify: str | None
    routing: "Routing"
    shared: bool
    timeout: int | None

    @property
    def key(self) -> str:
        # A fixed loop revisits the same card even as the schedule index changes.
        return self.routing.label or str(self.number)


@dataclass(frozen=True, slots=True)
class Routing:
    label: str = ""
    jump: str = ""
    routes: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Transition:
    following: int
    choices: dict[str, int] = field(default_factory=dict)


def routing(data: object) -> Routing:
    if not isinstance(data, dict):
        raise ValueError("Expected step settings.")
    label: object = data.get("id", "")
    jump: object = data.get("next_step", "")
    routes: object = data.get("routes", {})
    if not isinstance(label, str) or label == "END" or label and not IDENTIFIER.fullmatch(label):
        raise ValueError("Use a step ID like review. END is reserved.")
    if not isinstance(jump, str) or not isinstance(routes, dict) or jump and routes:
        raise ValueError("Choose either a next step or result routes.")
    for key, target in routes.items():
        if not isinstance(key, str) or not key.strip() or key != key.strip() or not isinstance(target, str):
            raise ValueError("Use nonempty result names and step IDs.")
    return Routing(label, jump, dict(routes))


def timeout_seconds(value: object) -> int:
    if type(value) is not int or not 1 <= value <= MAX_TIMEOUT_SECONDS:
        raise ValueError(f"Use a timeout of 1–{MAX_TIMEOUT_SECONDS} seconds.")
    return value


def transitions(settings: list[Routing], repeated: bool) -> list[Transition]:
    labels = {"END": len(settings)}
    for index, item in enumerate(settings):
        if not item.label:
            continue
        if item.label in labels:
            raise ValueError(f"Duplicate step ID: {item.label}.")
        labels[item.label] = index

    result: list[Transition] = []
    for index, item in enumerate(settings):
        if repeated and (item.routes or item.jump):
            raise ValueError("Use routes or fixed loops in a skill, not both.")
        unknown = (set(item.routes.values()) | ({item.jump} if item.jump else set())) - labels.keys()
        if unknown:
            raise ValueError(f"Unknown step ID at step {index+1}: {sorted(unknown)[0]}.")
        choices = {key: labels[target] for key, target in item.routes.items()}
        result.append(Transition(labels.get(item.jump, index + 1), choices))
    return result


@dataclass(frozen=True, slots=True)
class Plan:
    identity: str
    inputs: tuple[str, ...]
    steps: tuple[Step, ...]
    links: tuple[Transition, ...]
    legacy: str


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


class ReadPlanUseCase:
    def Execute(self, file: Path | bytes) -> Result[Plan]:
        # Read the exact bytes that identify this run's plan
        try:
            raw = file.read_bytes() if isinstance(file, Path) else file
            data: dict[str, object] = tomllib.loads(raw.decode("utf-8"))
        except (OSError, ValueError) as error:
            return Failure(str(error))

        # Parse and schedule the steps in their declared order
        steps = data.get("steps")
        if not isinstance(steps, list) or not steps:
            return Failure("Missing steps in skill.toml.")

        try:
            scheduled = self._schedule(steps)
            inputs = self._names(data.get("inputs", []))
            links = self._links(scheduled, len(steps))
            identity = self._identity(data, steps)
        except ValueError as error:
            return Failure(str(error))

        return Success(Plan(identity, inputs, scheduled, tuple(links), hashlib.sha256(raw).hexdigest()))

    def _links(self, steps: tuple[Step, ...], count: int) -> list[Transition]:
        if count != len(steps) and all(not step.routing.jump and not step.routing.routes for step in steps):
            return [Transition(i + 1) for i in range(len(steps))]
        return transitions([step.routing for step in steps], count != len(steps))

    def _identity(self, data: dict[str, object], steps: list[object]) -> str:
        # Keep source copies, bindings, ordering and routing in the compatibility key.
        structural = [{k: v for k, v in item.items() if k not in ("name", "instruction", "brief")}
                      for item in steps if isinstance(item, dict)]
        encoded = json.dumps({**data, "steps": structural}, sort_keys=True, default=str)
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def _schedule(self, steps: list[object]) -> tuple[Step, ...]:
        loops = [self._loop(item, n) for n, item in enumerate(steps, 1)]
        order = visits(loops)
        shared = any(isinstance(item, dict) and item.get('modules') for item in steps)
        operations = [self._step(item, shared, n) for n, item in enumerate(steps, 1)]
        return tuple(operations[i] for i in order)

    def _loop(self, data: object, number: int) -> tuple[int, int]:
        if not isinstance(data, dict):
            raise ValueError("Expected a step in skill.toml.")
        start: object = data.get("loop_from", number)
        passes: object = data.get("passes", 1)
        if type(start) is not int or type(passes) is not int:
            raise ValueError("Expected integer loop settings.")
        return start, passes

    def _step(self, data: object, shared: bool, number: int) -> Step:
        if not isinstance(data, dict) or data.get("mode") not in ("python", "model"):
            raise ValueError("Expected a model or Python step in skill.toml.")
        model = data["mode"] == "model"
        route = routing(data)
        if model and route.routes:
            raise ValueError("Result routes require a Python step.")
        return Step(
            number, self._field(data, "name"), self._names(data.get("inputs", [])),
            self._field(data, "output") if "output" in data else None,
            self._field(data, "instruction") if model else None,
            None if model else self._field(data, "execute"),
            self._field(data, "verify") if "verify" in data else None,
            route, shared, timeout_seconds(data["timeout_seconds"]) if "timeout_seconds" in data else None,
        )

    def _names(self, value: object) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(name, str) and name for name in value):
            raise ValueError("Expected a list of input names in skill.toml.")
        return tuple(value)

    def _field(self, data: dict[str, object], key: str) -> str:
        value = data.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Missing or invalid {key} in skill.toml.")
        return value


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


def _arguments(pairs: tuple[str, ...], allowed: set[str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for pair in pairs:
        name, separator, value = pair.partition("=")
        if not separator or name not in allowed or name in values or not value.strip():
            expected = ", ".join(sorted(allowed)) or "none"
            raise ValueError(f"Pass each requested name=value once. Expected: {expected}. "
                             "To change an earlier input, start a new run.")
        values[name] = value
    return values


def _paths(file: Path, inputs: tuple[str, ...]) -> dict[str, str]:
    if not file.exists():
        return {}
    data: object = json.loads(file.read_bytes())
    if not isinstance(data, dict):
        raise ValueError(f"Expected named paths in {file}.")
    paths: dict[str, str] = {}
    for name in inputs:
        if name not in data:
            continue
        value: object = data[name]
        if not isinstance(value, str) or not Path(value).is_absolute():
            raise ValueError(f"Expected an absolute path for {name} in {file}.")
        paths[name] = value
    return paths


def _replace_json(file: Path, data: object, *, indent: int | None = None) -> None:
    with tempfile.TemporaryDirectory(dir=file.parent) as temp:
        update = Path(temp) / file.name
        update.write_text(json.dumps(data, indent=indent), encoding="utf-8")
        update.replace(file)


@dataclass(frozen=True, slots=True)
class ConfigurePathsRequest:
    inputs: tuple[str, ...]
    pairs: tuple[str, ...]
    clear: bool


class PathSettings(TypedDict):
    file: str
    paths: dict[str, str]
    missing: list[str]


class ConfigurePathsUseCase:
    def Execute(self, request: ConfigurePathsRequest) -> Result[PathSettings]:
        # Reject conflicting edits before touching the saved paths
        if request.clear and request.pairs:
            return Failure("Use --clear without path assignments.")

        # Apply this folder's changes and report any inputs still needed
        file = _config_file()
        try:
            paths = self._configure(file, request)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(self._settings(file, paths, request.inputs))

    def _configure(self, file: Path, request: ConfigurePathsRequest) -> dict[str, str]:
        if request.clear:
            file.unlink(missing_ok=True)
            return {}

        paths = _paths(file, request.inputs)
        if not request.pairs:
            return paths

        changes = _arguments(request.pairs, set(request.inputs))
        paths.update({name: os.path.abspath(value) for name, value in changes.items()})
        file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        _replace_json(file, paths, indent=2)

        return paths

    def _settings(self, file: Path, paths: dict[str, str], inputs: tuple[str, ...]) -> PathSettings:
        missing = [name for name in inputs if name not in paths]
        return {"file": str(file), "paths": paths, "missing": missing}


class State(TypedDict):
    plan: str
    index: int
    values: dict[str, str]
    visited: NotRequired[list[int]]
    previous: NotRequired[int]
    run_id: NotRequired[str]
    total: NotRequired[int]


@dataclass(frozen=True, slots=True)
class Run:
    file: Path
    state: State
    # None prompts the next model step. An empty answer acknowledges a step with no output.
    answer: str | None = None


def _state_file(directory: Path) -> Path:
    file = directory.resolve() / "state.json"
    if file.is_relative_to(ROOT) or file.is_symlink():
        raise ValueError("Use a run directory outside the skill and a regular state file.")
    return file


@dataclass(frozen=True, slots=True)
class StartRunRequest:
    identity: str
    total: int
    inputs: tuple[str, ...]
    directory: Path | None
    pairs: tuple[str, ...]


class StartRunUseCase:
    def Execute(self, request: StartRunRequest) -> Result[Run]:
        # Resolve every external input before opening the run directory
        try:
            values = self._inputs(request.inputs, request.pairs)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        # Create the initial checkpoint without replacing an existing run
        state: State = {"plan": request.identity, "index": 0, "values": values,
                        "run_id": uuid4().hex, "total": request.total}
        try:
            file = self._create(request.directory, state)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(Run(file, state))

    def _inputs(self, inputs: tuple[str, ...], pairs: tuple[str, ...]) -> dict[str, str]:
        supplied = _arguments(pairs, set(inputs))
        if len(supplied) == len(inputs):
            return supplied

        values = {**_paths(_config_file(), inputs), **supplied}
        missing = [name for name in inputs if name not in values]
        if missing:
            raise ValueError("Retry start with " + " ".join(f'"{name}=<value>"' for name in missing))

        return values

    def _create(self, directory: Path | None, state: State) -> Path:
        if directory is None:
            directory = Path(tempfile.mkdtemp(prefix="skill-run-"))

        file = _state_file(directory)
        if not file.exists() and (file.parent / SCRIPT_STATE).exists():
            raise ValueError("Use a fresh run directory without existing script state.")
        record = _record(file.parent)
        record.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with file.open("x", encoding="utf-8") as initial:
            initial.write(json.dumps(state))
        try:
            _replace_json(record, {"directory": str(file.parent), "run_id": state["run_id"]})
        except OSError:
            file.unlink()
            raise

        return file


def _bound_inputs(step: Step, values: dict[str, str]) -> tuple[str, ...]:
    missing = [name for name in step.inputs if name not in values]
    if missing:
        raise ValueError("Missing input: " + ", ".join(missing))

    return tuple(values[key] for key in step.inputs)


def _editable_inputs(plan: Plan, index: int, visited: list[int]) -> set[str]:
    if index == len(plan.steps):
        return set()
    consumed = {key for i in visited for key in plan.steps[i].inputs}
    return set(plan.inputs).intersection(plan.steps[index].inputs) - consumed


@dataclass(frozen=True, slots=True)
class RetryQuestion:
    index: int
    output: str


def _retry_question(plan: Plan, state: State) -> RetryQuestion | None:
    """Only the model answer handed directly to a pending router can be revised."""
    index = state["index"]
    if index == len(plan.steps) or not plan.links[index].choices:
        return None

    previous = state.get("previous")
    if previous is None:
        # Older checkpoints recorded visits without their order. Never guess at a join.
        previous = _unique_predecessor(plan, index, state.get("visited", []))
    if previous is None:
        return None

    question = plan.steps[previous]
    if question.instruction is None or question.output is None:
        return None
    if plan.links[previous].following != index or question.output not in plan.steps[index].inputs:
        return None
    return RetryQuestion(previous, question.output)


def _unique_predecessor(plan: Plan, index: int, visited: list[int]) -> int | None:
    candidates: list[int] = []
    for i in visited:
        link = plan.links[i]
        if index in (link.choices.values() or [link.following]):
            candidates.append(i)
    return candidates[0] if len(candidates) == 1 else None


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
    link = plan.links[index]
    if link.choices or link.following >= len(plan.steps) or plan.steps[index].output:
        return False
    following = plan.steps[link.following]
    return following.instruction is not None and not following.inputs


def _terminal_output(plan: Plan, index: int) -> bool:
    link = plan.links[index]
    return not link.choices and link.following == len(plan.steps)


@dataclass(frozen=True, slots=True)
class ResumeRunRequest:
    plan: Plan
    directory: Path
    pairs: tuple[str, ...]


class ResumeRunUseCase:
    def Execute(self, request: ResumeRunRequest) -> Result[Run]:
        # Load a checkpoint from the same plan outside the skill directory
        try:
            file = _state_file(request.directory)
            state = self._read_state(file, request.plan)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        # Accept the current answer or a correction for a pending step
        try:
            return Success(self._resume(file, state, request))
        except ValueError as error:
            return Failure(str(error))

    def _read_state(self, file: Path, plan: Plan) -> State:
        state: object = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or state.get("plan") not in (plan.identity, plan.legacy):
            raise ValueError("This run belongs to a different plan. Start a new run.")

        index: object = state.get("index")
        values: object = state.get("values")
        if type(index) is not int or not 0 <= index <= len(plan.steps) or not isinstance(values, dict):
            raise ValueError("Invalid run progress.")

        visited: object = state.get("visited", list(range(index)))
        if not isinstance(visited, list) or not all(type(i) is int and 0 <= i < len(plan.steps) for i in visited):
            raise ValueError("Invalid visited steps.")
        expected = set(plan.inputs) | {plan.steps[i].output for i in visited if plan.steps[i].output is not None}
        if values.keys() != expected or not all(isinstance(v, str) and v.strip() for v in values.values()):
            raise ValueError("Invalid saved values.")

        saved: State = {"plan": plan.identity, "index": index, "values": values, "visited": visited}
        if "previous" in state:
            saved["previous"] = self._previous(state["previous"], visited)
        if isinstance(state.get("run_id"), str):
            saved.update(run_id=state["run_id"], total=len(plan.steps))
        return saved

    def _previous(self, value: object, visited: list[int]) -> int:
        if type(value) is not int or value not in visited:
            raise ValueError("Invalid previous step.")
        return value

    def _resume(self, file: Path, state: State, request: ResumeRunRequest) -> Run:
        index = state["index"]
        question = _retry_question(request.plan, state)
        answer = _answer_name(request.plan, index)
        editable = _editable_inputs(request.plan, index, state.get("visited", []))
        if question is not None:
            editable.add(question.output)
        supplied = _arguments(request.pairs, editable | ({answer} if answer else set()))

        # Replay a replacement through the original verifier before routing again.
        if question is not None and question.output in supplied:
            index = question.index
            answer = question.output
        response = supplied.pop(answer, "") if answer else ""
        if answer == "@result" and not response:
            raise ValueError('Supply "@result=<value>" to next.')

        resumed: State = {**state, "index": index, "values": {**state["values"], **supplied}}
        return Run(file, resumed, response)


@dataclass(frozen=True, slots=True)
class Script:
    path: Path
    arguments: tuple[str, ...]
    stdin: str
    directory: Path
    timeout: int | None
    shared: bool


def _wait_for_script(process: subprocess.Popen[bytes], script: Script) -> Result[int]:
    marker = _record(script.directory).with_suffix(".cancel")
    started = time.monotonic()
    try:
        while True:
            if marker.exists():
                return Failure(f"{script.path.name} cancelled.")
            interval = CANCEL_POLL_SECONDS
            if script.timeout is not None:
                interval = min(interval, started + script.timeout - time.monotonic())
            if interval <= 0:
                return Failure(f"{script.path.name} timed out after {script.timeout} seconds.")
            try:
                return Success(process.wait(timeout=interval))
            except subprocess.TimeoutExpired:
                continue
    finally:
        if process.poll() is None:
            process.kill()


def _capture(script: Script, state: Path, command: list[str]) -> Result[bytes]:
    # A descendant holding inherited pipe handles must not delay timeout or cancellation.
    with tempfile.TemporaryFile() as stdin, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        stdin.write(script.stdin.encode("utf-8"))
        stdin.seek(0)
        with subprocess.Popen(
            command, stdin=stdin, stdout=stdout, stderr=stderr,
            env=dict(os.environ, TEDDYPATH_STATE_DIR=str(state)),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as process:
            status = _wait_for_script(process, script)
        if isinstance(status, Failure):
            return status
        stdout.seek(0)
        if status.value == 0:
            return Success(stdout.read())
        stderr.seek(0)
        error_text = stderr.read().strip() or stdout.read().strip()
        message = error_text.decode("utf-8", errors="replace") or f"Exited with status {status.value}."
        return Failure(f"{script.path.name}: {message}")


def _run_script(script: Script) -> Result[bytes]:
    try:
        state = script.directory / SCRIPT_STATE
        state.mkdir(mode=0o700, exist_ok=True)
        if state.resolve() != state:
            return Failure("Script state must stay inside the run directory.")

        launcher = ROOT / "scripts" / "launch.py"
        prefix = [str(launcher)] if script.shared else []
        if script.shared and (not launcher.is_file() or launcher.resolve() != launcher):
            return Failure("Missing or invalid shared module launcher.")
        command = [sys.executable, "-I", "-S", "-B", "-X", "utf8", *prefix, str(script.path), *script.arguments]
        return _capture(script, state, command)
    except (OSError, ValueError) as error:
        return Failure(f"{script.path.name}: {error}")


@dataclass(frozen=True, slots=True)
class ExecuteStepRequest:
    step: Step
    values: dict[str, str]
    answer: str | None
    final: bool
    directory: Path


@dataclass(frozen=True, slots=True)
class StepOutput:
    text: str
    stdout: bytes | None


@dataclass(frozen=True, slots=True)
class StepExecution:
    output: StepOutput
    verification: Script | None


def _script_output(stdout: bytes, step: Step, final: bool) -> Result[StepOutput]:
    # Unbound terminal output has no textual consumer and may be binary.
    if final and step.output is None and step.verify is None:
        return Success(StepOutput("", stdout))

    try:
        text = stdout.decode("utf-8").rstrip("\r\n")
    except UnicodeDecodeError as error:
        return Failure(str(error))

    return Success(StepOutput(text, stdout))


def _require_output(step: Step, text: str) -> Failure | None:
    if step.output and not text.strip():
        return Failure(f"Expected a value for {step.output}.")
    return None


class ExecuteStepUseCase:
    def Execute(self, request: ExecuteStepRequest) -> Result[StepExecution]:
        # Require the agent's named answer and bind this step's inputs
        step = request.step
        if step.instruction is not None and step.output and not request.answer:
            return Failure(f'Supply "{step.output}=<value>" to next.')

        # Preflight both files before starting a script with side effects
        try:
            arguments = _bound_inputs(step, request.values)
            command = self._path(step.execute)
            verifier = self._path(step.verify)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        # Collect either the agent's answer or the script's exact output
        result = self._output(request, command, arguments)
        if isinstance(result, Failure):
            return result

        # Require a value before handing a named result to the verifier
        missing = _require_output(step, result.value.text)
        if missing is not None:
            return missing

        verification = None
        if verifier is not None:
            verification = Script(verifier, arguments, result.value.text, request.directory,
                                  step.timeout, step.shared)
        return Success(StepExecution(result.value, verification))

    def _path(self, name: str | None) -> Path | None:
        if name is None:
            return None

        path = ROOT / name
        if Path(name).parent != Path("scripts") or path.suffix != ".py" or not path.is_file():
            raise ValueError(f"Missing or invalid script: {name}")

        if path.resolve().parent != ROOT / "scripts" or path.is_symlink():
            raise ValueError(f"Expected a file inside scripts: {name}")

        return path

    def _output(
        self,
        request: ExecuteStepRequest,
        command: Path | None,
        arguments: tuple[str, ...],
    ) -> Result[StepOutput]:
        if command is None and request.answer is not None:
            return Success(StepOutput(request.answer, None))

        if command is None:
            return Failure("Expected an answer to the current model instruction.")

        script = Script(command, arguments, "", request.directory, request.step.timeout, request.step.shared)
        result = _run_script(script)
        if isinstance(result, Failure):
            return result

        return _script_output(result.value, request.step, request.final)


class VerifyStepUseCase:
    def Execute(self, request: Script) -> Result[None]:
        # Only the check's exit status determines acceptance
        verified = _run_script(request)
        if isinstance(verified, Failure):
            return verified

        return Success(None)


@dataclass(frozen=True, slots=True)
class SaveProgressRequest:
    file: Path
    state: State
    output: str | None
    text: str
    link: Transition | None = None


def _advance_state(state: State, output: str | None, text: str, link: Transition) -> Result[State]:
    target = link.choices.get(text.strip()) if link.choices else link.following
    if target is None:
        return Failure("Unknown result. Expected one of: " + ", ".join(link.choices))

    values = state["values"].copy()
    if output is not None:
        values[output] = text

    index = state["index"]
    visited = set(state.get("visited", []))
    visited.add(index)
    advanced: State = {**state, "index": target, "previous": index, "values": values, "visited": sorted(visited)}
    return Success(advanced)


class SaveProgressUseCase:
    def Execute(self, request: SaveProgressRequest) -> Result[State]:
        # Advance a fresh state so a failed write leaves this step pending
        link = request.link or Transition(request.state["index"] + 1)
        advanced = _advance_state(request.state, request.output, request.text, link)
        if isinstance(advanced, Failure):
            return advanced

        # Publish the checkpoint before releasing the next instruction
        try:
            _replace_json(request.file, advanced.value)
        except OSError as error:
            return Failure(f"Could not save progress: {error}")

        return advanced


@dataclass(frozen=True, slots=True)
class AdvanceStepRequest:
    file: Path
    state: State
    step: Step
    answer: str | None
    final: bool
    link: Transition


@dataclass(frozen=True, slots=True)
class CompletedStep:
    state: State
    output: StepOutput


@dataclass(frozen=True, slots=True)
class AdvanceStepOrchestrator:
    execute_step: ExecuteStepUseCase
    verify_step: VerifyStepUseCase
    save_progress: SaveProgressUseCase

    def Orchestrate(self, request: AdvanceStepRequest) -> Result[CompletedStep]:
        action = ExecuteStepRequest(
            request.step, request.state["values"], request.answer, request.final, request.file.parent
        )
        # Resolve the submitted answer or execute the bundled Python file
        execution = self.execute_step.Execute(action)
        if isinstance(execution, Failure):
            return execution

        checked: Result[None] = Success(None)
        if execution.value.verification is not None:
            # Run only a configured verifier on the successful result
            checked = self.verify_step.Execute(execution.value.verification)

        if isinstance(checked, Failure):
            return checked

        progress = SaveProgressRequest(request.file, request.state, request.step.output,
                                       execution.value.output.text, request.link)
        # Commit the result before advancing the run
        saved = self.save_progress.Execute(progress)
        if isinstance(saved, Failure):
            return saved

        completed = CompletedStep(saved.value, execution.value.output)
        return Success(completed)


class MockReply(TypedDict, total=False):
    stdout: str
    answer: str
    error: str
    check: bool


class MockCall(TypedDict):
    # Pairs preserve argument order even when JSON objects are sorted by another editor.
    inputs: list[list[str]]
    previous: NotRequired[str]
    stdin: NotRequired[str]


class MockOutcome(TypedDict):
    path: list[str]
    stdout: str | None
    blocked: str | None
    calls: NotRequired[list[MockCall]]


class MockCase(TypedDict):
    inputs: dict[str, str]
    steps: dict[str, list[MockReply]]
    expect: NotRequired[MockOutcome]


def _default_routes(plan: Plan) -> dict[int, str]:
    # Prefer a branch that is already known to finish, even when the first choice is a retry.
    routes: dict[int, str] = {}
    finished = {len(plan.steps)}
    pending = set(range(len(plan.steps)))
    while pending:
        before = len(pending)
        for index in sorted(pending, reverse=True):
            link = plan.links[index]
            if not link.choices and link.following in finished:
                finished.add(index)
                pending.remove(index)
                continue
            for key, target in link.choices.items():
                if target not in finished:
                    continue
                routes[index] = key
                finished.add(index)
                pending.remove(index)
                break
        if before == len(pending):
            raise ValueError("Choose routes that can reach the end of the skill.")
    return routes


def _answer_keys(plan: Plan) -> set[str]:
    # The final pass of a loop may hand off to a different instruction than earlier passes.
    return {step.key for index, step in enumerate(plan.steps) if _answer_name(plan, index) is not None}


def mock_template(plan: Plan) -> MockCase:
    """Derive sample data from the interface of each card without loading its files."""
    inputs = {name: f"Sample {name}" for name in plan.inputs}
    replies: dict[str, list[MockReply]] = {}
    routes = _default_routes(plan)
    answers = _answer_keys(plan)
    for index, step in enumerate(plan.steps):
        if step.key in replies:
            continue
        reply: MockReply = {}
        sample = f"Sample {step.output or 'result'}"
        if step.execute is not None:
            reply["stdout"] = routes.get(index, sample) + "\n"
        else:
            reply["answer"] = sample if step.key in answers else ""
        if step.verify is not None:
            reply["check"] = True
        replies[step.key] = [reply]
    return {"inputs": inputs, "steps": replies}


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Use each mock field only once.")
    return result


def _mock_reply(step: Step, raw: object) -> MockReply:
    label = f"Step {step.key}"
    if not isinstance(raw, dict):
        raise ValueError(f"{label}: provide a mock response object.")
    message: object = raw.get("error")
    if step.execute is not None and set(raw) == {"error"} and isinstance(message, str) and message.strip():
        return {"error": message}
    if "error" in raw:
        raise ValueError(f"{label}: a script failure requires only a nonempty error message.")

    field = "stdout" if step.execute is not None else "answer"
    expected = {field} if step.verify is None else {field, "check"}
    value: object = raw.get(field)
    if set(raw) != expected or not isinstance(value, str):
        raise ValueError(f"{label}: expected mock fields " + ", ".join(sorted(expected)) + f" with text for {field}.")
    reply: MockReply = {"stdout": value} if field == "stdout" else {"answer": value}
    if step.verify is None:
        return reply
    check: object = raw["check"]
    if not isinstance(check, bool):
        raise ValueError(f"{label}: use true or false for the mock check.")
    reply["check"] = check
    return reply


def _expected_call(raw: object) -> MockCall:
    if not isinstance(raw, dict) or raw.keys() - {"inputs", "previous", "stdin"}:
        raise ValueError("Use inputs and optional previous and stdin for each expected call.")
    pairs: object = raw.get("inputs")
    if not isinstance(pairs, list):
        raise ValueError("List the inputs of each expected call in argument order.")
    call: MockCall = {"inputs": []}
    for pair in pairs:
        if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(value, str) for value in pair):
            raise ValueError("Use pairs of input names and values in expected calls.")
        call["inputs"].append([pair[0], pair[1]])
    if not all(isinstance(value, str) for key, value in raw.items() if key != "inputs"):
        raise ValueError("Use text for previous and stdin in expected calls.")
    if "previous" in raw:
        call["previous"] = raw["previous"]
    if "stdin" in raw:
        call["stdin"] = raw["stdin"]
    return call


def _mock_expectation(raw: object) -> MockOutcome:
    if not isinstance(raw, dict) or set(raw) - {"calls"} != {"path", "stdout", "blocked"}:
        raise ValueError("Supply path, stdout and blocked in the expected result.")
    path: object = raw["path"]
    stdout: object = raw["stdout"]
    blocked: object = raw["blocked"]
    if not isinstance(path, list) or not path or not all(isinstance(key, str) and key for key in path):
        raise ValueError("Use a list of step keys for the expected path.")
    if stdout is not None and not isinstance(stdout, str):
        raise ValueError("Use text or null for the expected stdout.")
    if blocked is not None and not isinstance(blocked, str):
        raise ValueError("Use a failure stage or null for blocked.")
    if blocked is not None and (blocked not in ("script", "check", "output", "route") or stdout is not None):
        raise ValueError("Expect a blocked script, check, output or route with null stdout.")
    expected: MockOutcome = {"path": path, "stdout": stdout, "blocked": blocked}
    if "calls" not in raw:
        return expected
    calls: object = raw["calls"]
    if not isinstance(calls, list) or len(calls) != len(path):
        raise ValueError("Provide one expected call per step in the path.")
    expected["calls"] = [_expected_call(call) for call in calls]
    return expected


def read_mock(plan: Plan, raw: bytes) -> MockCase:
    if len(raw) > MAX_MOCK_BYTES:
        raise ValueError("Keep the mock file within 1 MiB.")
    try:
        data: object = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_fields)
    except RecursionError as error:
        raise ValueError("Too many nested fields in the mock file.") from error
    if not isinstance(data, dict) or data.keys() - {"inputs", "steps", "expect"}:
        raise ValueError("Use a mock object with inputs, steps and optional expect.")
    inputs: object = data.get("inputs")
    if not isinstance(inputs, dict) or inputs.keys() != set(plan.inputs):
        raise ValueError("Expected mock inputs: " + (", ".join(plan.inputs) or "none") + ".")
    if not all(isinstance(value, str) and value.strip() for value in inputs.values()):
        raise ValueError("Supply a nonempty sample value for every input.")

    steps = {step.key: step for step in plan.steps}
    replies: object = data.get("steps")
    if not isinstance(replies, dict) or replies.keys() != steps.keys():
        raise ValueError("Expected mock steps: " + ", ".join(steps) + ". Generate a new template for this skill.")
    case: MockCase = {"inputs": inputs, "steps": {}}
    answers = _answer_keys(plan)
    for key, step in steps.items():
        items: object = replies[key]
        if not isinstance(items, list) or not items:
            raise ValueError(f"Step {key}: supply a list with at least one mock response.")
        case["steps"][key] = [_mock_reply(step, item) for item in items]
        if key not in answers and any(reply.get("answer") for reply in case["steps"][key]):
            raise ValueError(f'Step {key}: use an empty answer to acknowledge this instruction.')
    if "expect" in data:
        case["expect"] = _mock_expectation(data["expect"])
    # Reject lone surrogate escapes before displaying any values or producing a trace.
    json.dumps(case, ensure_ascii=False).encode("utf-8")
    return case


class MockEvent(TypedDict):
    step: str
    inputs: dict[str, str]
    previous: NotRequired[str]
    stdout: NotRequired[str]
    answer: NotRequired[str]
    stdin: NotRequired[str]
    check: NotRequired[bool]
    error: NotRequired[str]
    retry: NotRequired[bool]


class MockReport(TypedDict):
    passed: bool
    actual: MockOutcome
    trace: list[MockEvent]
    different_call: NotRequired[int]


@dataclass(frozen=True, slots=True)
class MockRequest:
    plan: Plan
    case: MockCase


@dataclass(frozen=True, slots=True)
class _Blocked:
    stage: str
    reason: str
    event: MockEvent


@dataclass(frozen=True, slots=True)
class _Accepted:
    state: State
    text: str
    event: MockEvent


class RunMockUseCase:
    def Execute(self, request: MockRequest) -> Result[MockReport]:
        # Simulate the complete path using only supplied values and in-memory progress.
        try:
            trace = self._replay(request.plan, request.case)
        except ValueError as error:
            return Failure(str(error))

        # A blocked attempt can be the expected outcome of a failure test.
        report = self._compare(trace, request.case.get("expect"))
        return Success(report)

    def _compare(self, trace: "_Replay", expected: MockOutcome | None) -> MockReport:
        actual = trace.actual
        report: MockReport = {"passed": actual["blocked"] is None, "actual": actual, "trace": trace.events}
        if expected is None:
            return report

        report["passed"] = (expected["path"] == actual["path"] and expected["stdout"] == actual["stdout"]
                            and expected["blocked"] == actual["blocked"])
        if not report["passed"] or "calls" not in expected:
            return report
        for visit, (wanted, received) in enumerate(zip(expected["calls"], actual["calls"]), 1):
            if wanted == received:
                continue
            report["passed"] = False
            report["different_call"] = visit
            break
        return report

    def _replay(self, plan: Plan, case: MockCase) -> "_Replay":
        state: State = {"plan": plan.identity, "index": 0, "values": case["inputs"]}
        counts: dict[str, int] = {}
        events: list[MockEvent] = []
        previous = ""
        remaining = MAX_TRACE_BYTES
        budget = max(MAX_AUTO_STEPS, len(plan.steps)) + sum(len(items) - 1 for items in case["steps"].values())
        while state["index"] < len(plan.steps):
            if len(events) >= budget:
                raise ValueError("Mock step limit reached. Add a response that exits the repeated route.")
            step = plan.steps[state["index"]]
            items = case["steps"][step.key]
            visit = counts.get(step.key, 0)
            counts[step.key] = visit + 1
            reply = items[min(visit, len(items) - 1)]
            result = self._attempt(plan, state, reply, previous)
            event = result.event
            if isinstance(result, _Blocked):
                event["error"] = result.reason
                event["retry"] = visit + 1 < len(items)
            events.append(event)
            remaining -= len(json.dumps(event))
            if remaining < 0:
                raise ValueError("Mock trace exceeds 4 MiB. Shorten sample values or use fewer passes.")
            if event.get("retry"):
                continue
            if isinstance(result, _Blocked):
                return _replay_result(events, result.stage)
            previous = result.text if _needs_previous(plan, state["index"]) else ""
            state = result.state
        return _replay_result(events, None)

    def _attempt(
        self, plan: Plan, state: State, reply: MockReply, previous: str,
    ) -> _Accepted | _Blocked:
        index = state["index"]
        step = plan.steps[index]
        link = plan.links[index]
        arguments = _bound_inputs(step, state["values"])
        event: MockEvent = {"step": step.key, "inputs": dict(zip(step.inputs, arguments))}
        if previous:
            event["previous"] = previous
        if "error" in reply:
            return _Blocked("script", reply["error"], event)

        if "stdout" in reply:
            event["stdout"] = reply["stdout"]
            output = _script_output(reply["stdout"].encode("utf-8"), step, _terminal_output(plan, index))
        else:
            event["answer"] = reply["answer"] if _answer_name(plan, index) else ""
            output = Success(StepOutput(event["answer"], None))
        if isinstance(output, Failure):
            return _Blocked("output", output.reason, event)

        text = output.value.text
        if _answer_name(plan, index) and not text.strip():
            return _Blocked("output", "Supply the requested model answer.", event)
        missing = _require_output(step, text)
        if missing is not None:
            return _Blocked("output", missing.reason, event)
        if step.verify is not None:
            event["stdin"] = text
            event["check"] = reply["check"]
        if event.get("check") is False:
            return _Blocked("check", "Mock check rejected the result.", event)

        advanced = _advance_state(state, step.output, text, link)
        if isinstance(advanced, Failure):
            return _Blocked("route", advanced.reason, event)
        return _Accepted(advanced.value, text, event)


@dataclass(frozen=True, slots=True)
class _Replay:
    events: list[MockEvent]
    actual: MockOutcome


def _replay_result(events: list[MockEvent], blocked: str | None) -> _Replay:
    path = [event["step"] for event in events]
    stdout = events[-1].get("stdout") if blocked is None else None
    calls: list[MockCall] = []
    for event in events:
        call: MockCall = {"inputs": [[name, value] for name, value in event["inputs"].items()]}
        if "previous" in event:
            call["previous"] = event["previous"]
        if "stdin" in event:
            call["stdin"] = event["stdin"]
        calls.append(call)
    return _Replay(events, {"path": path, "stdout": stdout, "blocked": blocked, "calls": calls})


def _history() -> Path:
    return profile() / "runs" / _config_file().stem


def _record(directory: Path) -> Path:
    key = hashlib.sha256(os.path.normcase(str(directory.resolve())).encode("utf-8")).hexdigest()
    return _history() / f"{key}.json"


@contextmanager
def _exclusive(directory: Path) -> Iterator[None]:
    # A crashed runner releases the OS lock automatically.
    lock_path = profile() / "run-locks" / _record(directory).with_suffix(".lock").name
    lock_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with lock_path.open("a+b") as lock:
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("This run is busy. Stop it before retrying.") from error
        yield


class HistoryEntry(TypedDict):
    directory: str
    updated: str
    pending_step: int | None


def _registered(record: Path) -> HistoryEntry:
    data: object = json.loads(record.read_bytes())
    if not isinstance(data, dict) or not isinstance(data.get("directory"), str):
        raise ValueError("Invalid run record.")
    directory = Path(data["directory"])
    if not directory.is_absolute() or directory.resolve() != directory or _record(directory) != record:
        raise ValueError("Run folder has moved.")
    file = _state_file(directory)
    state: object = json.loads(file.read_bytes())
    if not isinstance(state, dict) or not data.get("run_id") or state.get("run_id") != data["run_id"]:
        raise ValueError("Run no longer matches its history.")
    index: object = state.get("index")
    if type(index) is not int:
        raise ValueError("Invalid run progress.")
    stamp = datetime.fromtimestamp(file.stat().st_mtime, timezone.utc)
    return {"directory": str(directory), "updated": stamp.isoformat(),
            "pending_step": None if index == state.get("total") else index + 1}


class ListRunsUseCase:
    def Execute(self, request: Path) -> Result[list[HistoryEntry]]:
        # Show only matching checkpoints, without saved inputs or results.
        try:
            return Success(self._entries(request))
        except OSError as error:
            return Failure(str(error))

    def _entries(self, folder: Path) -> list[HistoryEntry]:
        entries: list[HistoryEntry] = []
        for record in folder.glob("*.json"):
            try:
                entries.append(_registered(record))
            except (OSError, ValueError):
                continue
        return sorted(entries, key=lambda entry: entry["updated"], reverse=True)


class CancelRunUseCase:
    def Execute(self, request: Path) -> Result[str]:
        # Signal the active invocation without sending signals to arbitrary process IDs.
        record = _record(request)
        try:
            _registered(record)
            record.with_suffix(".active").replace(record.with_suffix(".cancel"))
        except (OSError, ValueError) as error:
            return Failure(f"No active run to cancel: {error}")

        return Success("Cancellation requested. Check history for the pending step.")


class CleanRunUseCase:
    def Execute(self, request: Path) -> Result[str]:
        # Verify ownership under the same lock used by next.
        try:
            with _exclusive(request):
                self._clean(request)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success("Removed run state and history.")

    def _clean(self, directory: Path) -> None:
        record = _record(directory)
        entry = _registered(record)
        folder = Path(entry["directory"])
        state = folder / SCRIPT_STATE
        if state.is_symlink() or state.resolve() != state:
            raise ValueError("Cannot clean linked script state.")
        if state.exists():
            shutil.rmtree(state)
        _state_file(folder).unlink()
        record.unlink()


class Arguments(argparse.Namespace):
    action: str
    yes: bool
    directory: Path | None
    clear: bool
    values: list[str]
    template: bool
    case: Path | None


@dataclass(frozen=True, slots=True)
class RunSkillCommand:
    list_runs: ListRunsUseCase
    clean_run: CleanRunUseCase
    cancel_run: CancelRunUseCase
    read_plan: ReadPlanUseCase
    configure_paths: ConfigurePathsUseCase
    start_run: StartRunUseCase
    resume_run: ResumeRunUseCase
    advance_step_orchestrator: AdvanceStepOrchestrator
    run_mock: RunMockUseCase

    def run(self, argv: list[str]) -> int:
        try:
            self._redirected_text()
            args = self._parse(argv)
            result = self._dispatch(args)
            return self._report(result)
        except (OSError, UnicodeError):
            return self._report(Failure("Could not write the skill result."))
        except Exception:
            logging.exception("Unexpected failure in the skill runner")
            return self._report(Failure("Could not complete the skill operation."))

    @classmethod
    def create(cls) -> "RunSkillCommand":
        advance_step_orchestrator = AdvanceStepOrchestrator(
            ExecuteStepUseCase(), VerifyStepUseCase(), SaveProgressUseCase()
        )
        return cls(ListRunsUseCase(), CleanRunUseCase(), CancelRunUseCase(), ReadPlanUseCase(),
                   ConfigurePathsUseCase(), StartRunUseCase(), ResumeRunUseCase(),
                   advance_step_orchestrator, RunMockUseCase())

    def _redirected_text(self) -> None:
        # A Windows pipe can default to a legacy code page even for Unicode paths
        for stream in (sys.stdout, sys.stderr):
            if isinstance(stream, TextIOWrapper):
                stream.reconfigure(encoding="utf-8", errors=stream.errors)

    def _parse(self, argv: list[str]) -> Arguments:
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="action", required=True)
        commands.add_parser("history", help="List this skill's run folders and pending steps.")
        cancel = commands.add_parser("cancel", help="Stop the active script or check.")
        cancel.add_argument("directory", type=Path)
        clean = commands.add_parser("clean", help="Delete a run's checkpoint and script state.")
        clean.add_argument("directory", type=Path)
        clean.add_argument("--yes", action="store_true")
        config = commands.add_parser("config", help="Show or save local input paths for this skill folder.")
        config.add_argument("--clear", action="store_true", help="Forget this folder's saved paths.")
        config.add_argument("values", nargs="*", metavar="name=path")
        mock = commands.add_parser("mock", help="Test offline with sample values. No skill code runs.")
        mock.add_argument("--template", action="store_true", help="Write a new mock JSON file or print it to stdout.")
        mock.add_argument("case", type=Path, nargs="?", metavar="FILE", help="Mock JSON file to create or replay.")
        start = commands.add_parser("start")
        start.add_argument("--directory", type=Path)
        start.add_argument("values", nargs="*")
        follow = commands.add_parser("next")
        follow.add_argument("directory", type=Path)
        follow.add_argument("values", nargs="*")
        return parser.parse_args(argv, namespace=Arguments())

    def _dispatch(self, args: Arguments) -> Result[str | bytes | MockReport]:
        if args.action == "history":
            return self._list_runs()

        if args.action == "cancel" and args.directory is not None:
            # Ask the runner holding this checkpoint to stop.
            return self.cancel_run.Execute(args.directory)

        if args.action == "clean" and args.directory is not None:
            return self._clean(args.directory, args.yes)

        file = ROOT / "skill.toml"
        # Load the ordered steps shared by configuration, start and resume
        plan = self.read_plan.Execute(file)
        if isinstance(plan, Failure):
            return plan

        if args.action == "config":
            return self._configure(plan.value, args)

        try:
            if args.action == "mock":
                return self._mock(plan.value, args)
            return self._run_locked(plan.value, args)
        except (OSError, ValueError) as error:
            return Failure(str(error))

    def _mock(self, plan: Plan, args: Arguments) -> Result[str | MockReport]:
        if args.template:
            return self._write_template(plan, args.case)
        if args.case is None:
            return Failure("Provide a mock JSON file or use mock --template FILE to create one.")

        with args.case.open("rb") as source:
            case = read_mock(plan, source.read(MAX_MOCK_BYTES + 1))
        request = MockRequest(plan, case)
        # Replay in memory without opening a live run or consulting the profile.
        return self.run_mock.Execute(request)

    def _write_template(self, plan: Plan, file: Path | None) -> Result[str]:
        contents = json.dumps(mock_template(plan), ensure_ascii=False, indent=2)
        if file is None:
            return Success(contents)
        with file.open("x", encoding="utf-8", newline="\n") as output:
            output.write(contents + "\n")
        return Success(f"Created {file}. Edit the sample values, then run mock with this file.")

    def _list_runs(self) -> Result[str]:
        # List local runs even after a plan change.
        history = self.list_runs.Execute(_history())
        if isinstance(history, Failure):
            return history
        return Success(json.dumps(history.value, indent=2))

    def _clean(self, directory: Path, confirmed: bool) -> Result[str]:
        if not confirmed:
            return Failure("Pass --yes to delete state.json and all script-state files for this run.")
        # Remove only files owned by a recorded run.
        return self.clean_run.Execute(directory)

    def _run_locked(self, plan: Plan, args: Arguments) -> Result[str | bytes]:
        if args.directory is None:
            return self._start_temporary(plan, args)

        with _exclusive(args.directory):
            opened = self._open(plan, args)
            if isinstance(opened, Failure):
                return opened
            return self._interruptible(plan, opened.value)

    def _start_temporary(self, plan: Plan, args: Arguments) -> Result[str | bytes]:
        opened = self._open(plan, args)
        if isinstance(opened, Failure):
            return opened
        with _exclusive(opened.value.file.parent):
            return self._interruptible(plan, opened.value)

    def _interruptible(self, plan: Plan, run: Run) -> Result[str | bytes]:
        record = _record(run.file.parent)
        record.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        active = record.with_suffix(".active")
        cancelled = record.with_suffix(".cancel")
        cancelled.unlink(missing_ok=True)
        active.touch()
        try:
            return self._advance(plan, run)
        except KeyboardInterrupt:
            return Failure(f"Cancelled. Check the last checkpoint before retrying.\nRun directory: {run.file.parent}")
        finally:
            active.unlink(missing_ok=True)
            cancelled.unlink(missing_ok=True)

    def _configure(self, plan: Plan, args: Arguments) -> Result[str]:
        request = ConfigurePathsRequest(plan.inputs, tuple(args.values), args.clear)
        # Read or update the paths associated with this skill folder
        settings = self.configure_paths.Execute(request)
        if isinstance(settings, Failure):
            return settings

        return Success(json.dumps(settings.value))

    def _open(self, plan: Plan, args: Arguments) -> Result[Run]:
        if args.action == "start":
            start = StartRunRequest(plan.identity, len(plan.steps), plan.inputs, args.directory, tuple(args.values))
            # Record a new run using explicit inputs and local defaults
            return self.start_run.Execute(start)

        if args.directory is None:
            return Failure("Supply a run directory to next.")

        resume = ResumeRunRequest(plan, args.directory, tuple(args.values))
        # Resume only the pending step in an existing run
        return self.resume_run.Execute(resume)

    def _advance(self, plan: Plan, run: Run) -> Result[str | bytes]:
        state = run.state
        answer = run.answer
        previous = ""
        budget = max(MAX_AUTO_STEPS, len(plan.steps))
        while state["index"] < len(plan.steps):
            index = state["index"]
            step = plan.steps[index]
            if step.instruction is not None and answer is None:
                return self._show(plan, state, previous, run.file.parent)

            if _record(run.file.parent).with_suffix(".cancel").exists():
                return self._pending(plan, state, "Cancelled.", run.file.parent)
            if budget == 0:
                return self._pending(plan, state, "Automatic step limit reached. Resume with next.", run.file.parent)
            budget -= 1
            link = plan.links[index]
            final = _terminal_output(plan, index)
            request = AdvanceStepRequest(run.file, state, step, answer, final, link)
            # Advance one dependent step before choosing what to show next
            completed = self.advance_step_orchestrator.Orchestrate(request)
            if isinstance(completed, Failure):
                return self._pending(plan, state, completed.reason, run.file.parent)

            output = completed.value.output
            if completed.value.state["index"] == len(plan.steps) and output.stdout is not None:
                return Success(output.stdout)

            state = completed.value.state
            previous = output.text if _needs_previous(plan, index) else ""
            answer = None

        return Success("DONE")

    def _show(self, plan: Plan, state: State, previous: str, directory: Path) -> Result[str]:
        index = state["index"]
        step = plan.steps[index]
        try:
            inputs = _bound_inputs(step, state["values"])
        except ValueError as error:
            return self._pending(plan, state, str(error), directory)

        lines = [f"Run directory: {directory}", f"{index + 1}. {step.name}\n{step.instruction}"]
        for name, value in zip(step.inputs, inputs):
            lines.append(name + " = " + json.dumps(value, ensure_ascii=False))

        if not step.inputs and previous:
            lines.append("Previous result = " + json.dumps(previous, ensure_ascii=False))

        answer = _answer_name(plan, index)
        result = f' "{answer}=<value>"' if answer else ""
        lines.append(f'When complete, run: python -I -S -B -X utf8 scripts/run.py next "{directory}"{result}')
        return Success("\n".join(lines))

    def _pending(self, plan: Plan, state: State, reason: str, directory: Path) -> Failure:
        index = state["index"]
        options = _editable_inputs(plan, index, state.get("visited", []))
        question = _retry_question(plan, state)
        if question is not None:
            options.add(question.output)
        arguments = " ".join(f'"{name}=<value>"' for name in sorted(options))
        hint = f"\nOptional corrections on next: {arguments}" if arguments else ""
        return Failure(f"{plan.steps[index].name} — {reason}{hint}\nRun directory: {directory}")

    def _report(self, result: Result[str | bytes | MockReport]) -> int:
        if isinstance(result, Failure):
            print(f"BLOCKED: {result.reason}", file=sys.stderr)
            return 1

        if isinstance(result.value, bytes):
            sys.stdout.buffer.write(result.value)
            sys.stdout.buffer.flush()
            return 0

        if isinstance(result.value, dict):
            print(json.dumps(result.value, ensure_ascii=False, indent=2), flush=True)
            return 0 if result.value["passed"] else 1

        print(result.value, flush=True)
        return 0


def main() -> None:
    command = RunSkillCommand.create()
    sys.exit(command.run(sys.argv[1:]))


if __name__ == "__main__":
    main()
