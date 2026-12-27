"""Run the trusted duplicate-check example with a local Python 3.11+ interpreter."""
import argparse
from dataclasses import dataclass
from io import TextIOWrapper
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from typing import Final, Generic, NotRequired, Sequence, TypeAlias, TypedDict, TypeVar


ROOT: Final = Path(__file__).resolve().parent
SCRIPT_STATE: Final = "script-state"
_Output = TypeVar("_Output", covariant=True)


@dataclass(frozen=True)
class Success(Generic[_Output]):
    value: _Output


@dataclass(frozen=True, slots=True)
class Failure:
    reason: str


Result: TypeAlias = Success[_Output] | Failure


@dataclass(frozen=True, slots=True)
class DeclaredScript:
    field: str
    name: str | None


@dataclass(frozen=True, slots=True)
class Step:
    name: str
    instruction: str | None
    execute: DeclaredScript | None
    verify: DeclaredScript | None


Steps: TypeAlias = tuple[Step | Failure, ...]


class ReadStepsUseCase:
    def Execute(self, file: Path) -> Result[Steps]:
        # Parse the workflow once per command, without running bundled code
        try:
            plan: dict[str, object] = tomllib.loads(file.read_text(encoding="utf-8"))
            steps = self._steps(plan.get("steps"))
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(steps)

    def _steps(self, entries: object) -> Steps:
        if not isinstance(entries, list) or not entries:
            raise ValueError("Missing steps in skill.toml.")

        return tuple(self._declaration(entry) for entry in entries)

    def _declaration(self, entry: object) -> Step | Failure:
        # A bad future declaration must not hide previously completed work
        try:
            return self._step(entry)
        except ValueError as error:
            return Failure(str(error))

    def _step(self, data: object) -> Step:
        if not isinstance(data, dict) or data.get("mode") not in ("model", "python"):
            raise ValueError("Expected a model or Python step.")

        name: object = data.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Expected a step name.")

        verifier = self._script(data, "verify") if "verify" in data else None
        if data["mode"] == "python":
            return Step(name, None, self._script(data, "execute"), verifier)

        instruction: object = data.get("instruction")
        if not isinstance(instruction, str) or not instruction.strip():
            raise ValueError("Expected a model instruction.")

        return Step(name, instruction, None, verifier)

    def _script(self, data: dict[str, object], field: str) -> DeclaredScript:
        # An invalid declaration must block its own step, never act like an omitted check.
        value = data.get(field)
        return DeclaredScript(field, value if isinstance(value, str) else None)


class Report(TypedDict):
    rows: int
    extra_rows: int
    repeated_ids: list[str]


def _report(data: object) -> Report:
    if not isinstance(data, dict):
        raise ValueError("Expected a duplicate report.")

    rows: object = data.get("rows")
    extra: object = data.get("extra_rows")
    repeated: object = data.get("repeated_ids")
    if type(rows) is not int or type(extra) is not int:
        raise ValueError("Expected integer row counts.")

    if not isinstance(repeated, list) or not all(isinstance(key, str) for key in repeated):
        raise ValueError("Expected a list of repeated IDs.")

    return {"rows": rows, "extra_rows": extra, "repeated_ids": repeated}


class RunState(TypedDict):
    index: int
    csv: NotRequired[str]
    result: NotRequired[Report]


@dataclass(frozen=True, slots=True)
class Run:
    file: Path
    state: RunState


def _state_file(directory: Path) -> Path:
    file = directory.resolve() / "state.json"
    if file.is_symlink() or file.resolve().is_relative_to(ROOT):
        raise ValueError("Use a regular state file outside the skill.")

    return file


class StartRunUseCase:
    def Execute(self, directory: Path | None) -> Result[Run]:
        state: RunState = {"index": 0}
        # Claim a fresh checkpoint without overwriting a previous run
        try:
            file = self._create(directory, state)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(Run(file, state))

    def _create(self, directory: Path | None, state: RunState) -> Path:
        if directory is None:
            directory = Path(tempfile.mkdtemp(prefix="duplicate-check-"))

        file = _state_file(directory)
        if not file.exists() and (file.parent / SCRIPT_STATE).exists():
            raise ValueError("Use a fresh run directory without existing script state.")
        with file.open("x", encoding="utf-8") as initial:
            initial.write(json.dumps(state))

        return file


@dataclass(frozen=True, slots=True)
class ResumeRunRequest:
    directory: Path
    csv: str | None
    count: int


class ResumeRunUseCase:
    def Execute(self, request: ResumeRunRequest) -> Result[Run]:
        # Validate the checkpoint and bind the CSV only on the input step
        try:
            file = _state_file(request.directory)
            saved: object = json.loads(file.read_text(encoding="utf-8"))
            state = self._restore(saved, request)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(Run(file, state))

    def _restore(self, data: object, request: ResumeRunRequest) -> RunState:
        if not isinstance(data, dict):
            raise ValueError("Invalid run progress.")

        index: object = data.get("index")
        if type(index) is not int or not 0 <= index <= request.count:
            raise ValueError("Invalid run progress.")

        if request.csv is not None and index != 0:
            raise ValueError("Only the input step accepts a CSV path.")

        csv: object = data.get("csv")
        if request.csv is not None and request.csv.strip():
            csv = str(Path(request.csv).resolve())

        state: RunState = {"index": index}
        if isinstance(csv, str) and csv.strip():
            state["csv"] = csv

        if index < request.count and "csv" not in state:
            raise ValueError("No CSV supplied. Choose an orders CSV and retry.")

        if "result" in data:
            state["result"] = _report(data["result"])

        return state


@dataclass(frozen=True, slots=True)
class StepFiles:
    counter: Path | None
    verifier: Path | None


class ResolveStepFilesUseCase:
    def Execute(self, step: Step) -> Result[StepFiles]:
        # Check all configured files before running anything in this step
        try:
            verifier = self._path(step.verify)
            counter = self._path(step.execute)
        except (OSError, ValueError) as error:
            return Failure(str(error))

        return Success(StepFiles(counter, verifier))

    def _path(self, script: DeclaredScript | None) -> Path | None:
        if script is None:
            return None

        name = script.name
        if name is None or not name.strip():
            raise ValueError(f"Expected a script path for {script.field}.")

        relative = Path(name)
        if relative.parent != Path("steps") or relative.suffix != ".py":
            raise ValueError(f"Expected a Python file inside steps for {script.field}.")

        file = ROOT / relative
        if not file.is_file():
            raise ValueError(f"Missing script: {name}")

        if file.is_symlink() or file.resolve().parent != ROOT / "steps":
            raise ValueError(f"Expected a Python file inside steps for {script.field}.")

        return file


@dataclass(frozen=True, slots=True)
class ScriptRequest:
    path: Path
    state: RunState
    directory: Path


def _script(request: ScriptRequest) -> Result[str]:
    try:
        state = request.directory / SCRIPT_STATE
        state.mkdir(mode=0o700, exist_ok=True)
        if state.resolve() != state:
            return Failure("Script state must stay inside the run directory.")

        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(request.path)],
            input=json.dumps(request.state), capture_output=True, text=True, encoding="utf-8",
            env=dict(os.environ, TEDDYPATH_STATE_DIR=str(state)),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    except (OSError, ValueError) as error:
        return Failure(str(error))

    if process.returncode:
        return Failure(process.stderr.strip() or "Script failed")

    return Success(process.stdout.strip())


class CountOrdersUseCase:
    def Execute(self, request: ScriptRequest) -> Result[RunState]:
        # Count duplicates from the previously accepted input
        output = _script(request)
        if isinstance(output, Failure):
            return output

        # Include only a well-formed report in the candidate checkpoint
        try:
            report = _report(json.loads(output.value))
        except json.JSONDecodeError as error:
            return Failure(f"Invalid report: {error}")
        except ValueError as error:
            return Failure(str(error))

        pending: RunState = {**request.state, "result": report}
        return Success(pending)


class VerifyStepUseCase:
    def Execute(self, request: ScriptRequest) -> Result[None]:
        # Accept the candidate only when the configured check exits successfully
        output = _script(request)
        if isinstance(output, Failure):
            return output

        return Success(None)


class SaveProgressUseCase:
    def Execute(self, request: Run) -> Result[RunState]:
        advanced: RunState = {**request.state, "index": request.state["index"] + 1}
        # Atomically replace the checkpoint after all checks succeed
        try:
            self._save(request.file, advanced)
        except OSError as error:
            return Failure(str(error))

        return Success(advanced)

    def _save(self, file: Path, state: RunState) -> None:
        with tempfile.TemporaryDirectory(dir=file.parent) as temp:
            staged = Path(temp) / file.name
            staged.write_text(json.dumps(state), encoding="utf-8")
            staged.replace(file)


@dataclass(frozen=True, slots=True)
class AdvanceStepRequest:
    file: Path
    state: RunState
    step: Step


@dataclass(frozen=True, slots=True)
class AdvanceStepOrchestrator:
    resolve_step_files: ResolveStepFilesUseCase
    count_orders: CountOrdersUseCase
    verify_step: VerifyStepUseCase
    save_progress: SaveProgressUseCase

    def Orchestrate(self, request: AdvanceStepRequest) -> Result[RunState]:
        if request.step.execute is None and request.step.verify is None:
            current = Run(request.file, request.state)
            # Acknowledge an unchecked model step without invoking Python
            return self.save_progress.Execute(current)

        # Resolve the required scripts for this step only
        scripts = self.resolve_step_files.Execute(request.step)
        if isinstance(scripts, Failure):
            return scripts

        candidate: Result[RunState] = Success(request.state)
        if scripts.value.counter is not None:
            count = ScriptRequest(scripts.value.counter, request.state, request.file.parent)
            # Attach the duplicate report to the proposed checkpoint
            candidate = self.count_orders.Execute(count)

        if isinstance(candidate, Failure):
            return candidate

        verified: Result[None] = Success(None)
        if scripts.value.verifier is not None:
            check = ScriptRequest(scripts.value.verifier, candidate.value, request.file.parent)
            # Verify either the selected CSV or the newly computed report
            verified = self.verify_step.Execute(check)

        if isinstance(verified, Failure):
            return verified

        accepted = Run(request.file, candidate.value)
        # Advance only after successful execution and verification
        return self.save_progress.Execute(accepted)


class Arguments(argparse.Namespace):
    action: str
    directory: Path | None
    csv: str | None


@dataclass(frozen=True, slots=True)
class DuplicateCheckCommand:
    read_steps: ReadStepsUseCase
    start_run: StartRunUseCase
    resume_run: ResumeRunUseCase
    advance_step_orchestrator: AdvanceStepOrchestrator

    @classmethod
    def create(cls) -> "DuplicateCheckCommand":
        advance_step_orchestrator = AdvanceStepOrchestrator(
            ResolveStepFilesUseCase(), CountOrdersUseCase(), VerifyStepUseCase(), SaveProgressUseCase()
        )
        return cls(ReadStepsUseCase(), StartRunUseCase(), ResumeRunUseCase(), advance_step_orchestrator)

    def run(self, argv: list[str]) -> int:
        try:
            self._redirected_text()
            args = self._parse(argv)
            return self._dispatch(args)
        except (OSError, UnicodeError):
            return self._report(Failure("Could not write the duplicate check result."))
        except Exception:
            logging.exception("Unexpected failure in the duplicate check")
            return self._report(Failure("Could not complete the duplicate check."))

    def _redirected_text(self) -> None:
        # Keep the run directory readable even when the parent uses a legacy code page
        for stream in (sys.stdout, sys.stderr):
            if isinstance(stream, TextIOWrapper):
                stream.reconfigure(encoding="utf-8", errors=stream.errors)

    def _parse(self, argv: list[str]) -> Arguments:
        parser = argparse.ArgumentParser()
        commands = parser.add_subparsers(dest="action", required=True)
        start = commands.add_parser("start")
        start.add_argument("--directory", type=Path)
        follow = commands.add_parser("next")
        follow.add_argument("directory", type=Path)
        follow.add_argument("csv", nargs="?")
        return parser.parse_args(argv, namespace=Arguments())

    def _dispatch(self, args: Arguments) -> int:
        file = ROOT / "skill.toml"
        # Read the ordered steps for this invocation
        steps = self.read_steps.Execute(file)
        if isinstance(steps, Failure):
            return self._report(steps)

        if args.action == "start":
            return self._start(args.directory, steps.value)

        if args.directory is None:
            return self._report(Failure("Supply a run directory to next."))

        request = ResumeRunRequest(args.directory, args.csv, len(steps.value))
        # Require the source CSV before examining the pending step's scripts
        opened = self.resume_run.Execute(request)
        if isinstance(opened, Failure):
            return self._report(opened)

        return self._advance(opened.value, steps.value)

    def _start(self, directory: Path | None, steps: Steps) -> int:
        step = steps[0]
        if isinstance(step, Failure):
            return self._report(step)

        # Start with the first instruction and an empty checkpoint
        opened = self.start_run.Execute(directory)
        if isinstance(opened, Failure):
            return self._report(opened)

        first = self._instruction(step, opened.value.state)
        return self._report(Success(f"{opened.value.file.parent}\n{first}"))

    def _advance(self, run: Run, steps: Steps) -> int:
        state = run.state
        completed: list[Step] = []
        while state["index"] < len(steps):
            step = steps[state["index"]]
            if isinstance(step, Failure):
                return self._report(step, completed)

            if completed and step.instruction is not None:
                return self._report(Success(self._instruction(step, state)), completed)

            request = AdvanceStepRequest(run.file, state, step)
            # Finish the pending step before continuing to the next Python operation
            advanced = self.advance_step_orchestrator.Orchestrate(request)
            if isinstance(advanced, Failure):
                return self._report(advanced, completed)

            completed.append(step)
            state = advanced.value

        return self._report(Success("DONE"), completed)

    def _instruction(self, step: Step, state: RunState) -> str:
        index = state["index"]
        heading = f"{index + 1}. {step.name}"
        if step.instruction is None:
            return heading

        lines = [heading, step.instruction]
        if "result" in state:
            lines.append(json.dumps(state["result"]))

        return "\n".join(lines)

    def _report(self, result: Result[str], completed: Sequence[Step] = ()) -> int:
        for step in completed:
            print(f"Passed: {step.name}" if step.verify is not None else f"Completed: {step.name} (no verifier)")

        if isinstance(result, Failure):
            print(f"BLOCKED: {result.reason}", file=sys.stderr)
            return 1

        print(result.value)
        return 0


def main() -> None:
    command = DuplicateCheckCommand.create()
    sys.exit(command.run(sys.argv[1:]))


if __name__ == "__main__":
    main()
