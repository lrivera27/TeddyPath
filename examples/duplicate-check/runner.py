"""Run the trusted example from any working directory with Python 3.11+."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
from typing import Final, Literal, NotRequired, TypedDict


class ModelStep(TypedDict):
    mode: Literal["model"]
    name: str
    instruction: str
    verify: NotRequired[str]


class PythonStep(TypedDict):
    mode: Literal["python"]
    name: str
    execute: str
    verify: NotRequired[str]


class Report(TypedDict):
    rows: int
    extra_rows: int
    repeated_ids: list[str]


class RunState(TypedDict):
    index: int
    csv: NotRequired[str]
    result: NotRequired[Report]


ROOT: Final[Path] = Path(__file__).resolve().parent
STEPS: Final[list[ModelStep | PythonStep]] = tomllib.loads((ROOT / "skill.toml").read_text(encoding="utf-8"))["steps"]
SCRIPT_TIMEOUT_SECONDS: Final = 30


@dataclass(frozen=True)
class Blocked:
    reason: str


def _script(path: Path, state: RunState) -> str | Blocked:
    try:
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(path)],
            input=json.dumps(state), capture_output=True, text=True, encoding="utf-8",
            timeout=SCRIPT_TIMEOUT_SECONDS, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as error:
        return Blocked(str(error))

    if process.returncode:
        return Blocked(process.stderr.strip() or "Script failed")

    return process.stdout.strip()


class RunPythonStep:
    def Execute(self, path: Path, state: RunState) -> Report | Blocked:
        output = _script(path, state)
        if isinstance(output, Blocked):
            return output

        return self._report(output)

    def _report(self, output: str) -> Report | Blocked:
        try:
            data: object = json.loads(output)
        except json.JSONDecodeError as error:
            return Blocked(f"Invalid report: {error}")

        if not isinstance(data, dict):
            return Blocked("Expected a duplicate report.")

        rows: object = data.get("rows")
        extra: object = data.get("extra_rows")
        repeated: object = data.get("repeated_ids")
        if type(rows) is not int or type(extra) is not int:
            return Blocked("Expected integer row counts.")

        if not isinstance(repeated, list) or not all(isinstance(key, str) for key in repeated):
            return Blocked("Expected a list of repeated IDs.")

        return {"rows": rows, "extra_rows": extra, "repeated_ids": repeated}


class VerifyStep:
    def Execute(self, path: Path, state: RunState) -> Blocked | None:
        output = _script(path, state)
        if isinstance(output, Blocked):
            return output

        return None


class SaveProgress:
    def Execute(self, file: Path, state: RunState) -> RunState | Blocked:
        advanced = state.copy()
        advanced["index"] += 1

        temp = file.with_suffix(".tmp")
        try:
            temp.write_text(json.dumps(advanced), encoding="utf-8")
            temp.replace(file)
        except OSError as error:
            return Blocked(str(error))

        return advanced


@dataclass(frozen=True)
class AdvanceStepOrchestrator:
    run_python_step: RunPythonStep
    verify_step: VerifyStep
    save_progress: SaveProgress

    def Orchestrate(self, file: Path, state: RunState, step: ModelStep | PythonStep) -> RunState | Blocked:
        if step.get("mode") not in ("python", "model"):
            return Blocked("Expected a model or Python step.")

        verifier = self._path(step["verify"], "verify") if "verify" in step else None
        if isinstance(verifier, Blocked):
            return verifier

        path = self._path(step.get("execute"), "execute") if step["mode"] == "python" else None
        if isinstance(path, Blocked):
            return path

        report = self.run_python_step.Execute(path, state) if path is not None else None
        if isinstance(report, Blocked):
            return report

        pending = state.copy()
        if report is not None:
            pending["result"] = report

        failure = self.verify_step.Execute(verifier, pending) if verifier is not None else None
        if failure is not None:
            return failure

        return self.save_progress.Execute(file, pending)

    def _path(self, name: object, field: str) -> Path | Blocked:
        if not isinstance(name, str) or not name.strip():
            return Blocked(f"Expected a script path for {field}.")

        path = ROOT / name
        if not path.is_file():
            return Blocked(f"Missing script: {name}")

        return path


def _show(state: RunState) -> None:
    index = state["index"]
    if index == len(STEPS):
        print("DONE")
        return

    step = STEPS[index]
    print(f'{index + 1}. {step["name"]}')
    if "mode" not in step or step["mode"] != "model":
        return

    print(step["instruction"])
    if "result" in state:
        print(json.dumps(state["result"]))


def _start(directory: Path | None) -> None:
    if directory is None:
        directory = Path(tempfile.mkdtemp(prefix="duplicate-check-"))

    state: RunState = {"index": 0}
    with (directory / "state.json").open("x", encoding="utf-8") as initial:
        initial.write(json.dumps(state))

    print(directory)
    _show(state)


def _load(file: Path, csv: str | None) -> RunState | Blocked:
    state: RunState = json.loads(file.read_text(encoding="utf-8"))
    if csv is not None and state["index"] != 0:
        return Blocked("Only the input step accepts a CSV path.")

    if csv is not None and csv.strip():
        state["csv"] = str(Path(csv).resolve())

    if state["index"] < len(STEPS) and "csv" not in state:
        return Blocked("No CSV supplied. Choose an orders CSV and retry.")

    return state


def run(directory: Path, csv: str | None, advance_step_orchestrator: AdvanceStepOrchestrator) -> None:
    file = directory / "state.json"
    state = _load(file, csv)
    if isinstance(state, Blocked):
        sys.exit(f"BLOCKED: {state.reason}")

    while state["index"] < len(STEPS):
        step = STEPS[state["index"]]
        advanced = advance_step_orchestrator.Orchestrate(file, state, step)
        if isinstance(advanced, Blocked):
            sys.exit(f"BLOCKED: {advanced.reason}")

        print(f'Passed: {step["name"]}' if "verify" in step else f'Completed: {step["name"]} (no verifier)')
        state = advanced
        if state["index"] == len(STEPS) or STEPS[state["index"]].get("mode") == "model":
            break

    _show(state)


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("start")
    start.add_argument("--directory", type=Path)
    follow = commands.add_parser("next")
    follow.add_argument("directory", type=Path)
    follow.add_argument("csv", nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "start":
            _start(args.directory)
            return

        advance_step_orchestrator = AdvanceStepOrchestrator(RunPythonStep(), VerifyStep(), SaveProgress())
        run(args.directory, args.csv, advance_step_orchestrator)
    except (OSError, ValueError) as error:
        sys.exit(f"BLOCKED: {error}")


if __name__ == "__main__":
    main()
