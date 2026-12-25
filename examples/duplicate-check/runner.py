"""Run the trusted example from any working directory with Python 3.11+."""
import argparse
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


def script(path: str, state: RunState) -> str:
    process = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(ROOT / path)],
        input=json.dumps(state), capture_output=True, text=True, encoding="utf-8",
        timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    if process.returncode:
        raise ValueError(process.stderr.strip() or "Script failed")
    return process.stdout.strip()


def show(state: RunState) -> None:
    index = state["index"]
    if index == len(STEPS):
        print("DONE")
        return
    step = STEPS[index]
    print(f'{index + 1}. {step["name"]}')
    if step["mode"] == "model":
        print(step["instruction"])
        if "result" in state:
            print(json.dumps(state["result"]))


def advance(directory: Path, csv: str | None) -> None:
    file = directory / "state.json"
    state: RunState = json.loads(file.read_text(encoding="utf-8"))
    if csv and state["index"] != 0:
        raise ValueError("Only the input step accepts a CSV path.")
    if csv:
        state["csv"] = str(Path(csv).resolve())
    while state["index"] < len(STEPS):
        step = STEPS[state["index"]]
        if step["mode"] == "python":
            state["result"] = json.loads(script(step["execute"], state))
        if "verify" in step:
            script(step["verify"], state)
        print(f'Passed: {step["name"]}' if "verify" in step else f'Completed: {step["name"]} (no verifier)')
        state["index"] += 1
        temp = directory / "state.tmp"
        temp.write_text(json.dumps(state), encoding="utf-8")
        temp.replace(file)
        if state["index"] == len(STEPS) or STEPS[state["index"]]["mode"] == "model":
            break
    show(state)


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    start = commands.add_parser("start")
    start.add_argument("--directory", type=Path)
    follow = commands.add_parser("next")
    follow.add_argument("directory", type=Path)
    follow.add_argument("csv", nargs="?")
    args = parser.parse_args()
    if args.action == "start":
        directory: Path = args.directory or Path(tempfile.mkdtemp(prefix="duplicate-check-"))
        with (directory / "state.json").open("x", encoding="utf-8") as initial:
            initial.write('{"index": 0}')
        print(directory)
        show({"index": 0})
    else:
        try:
            advance(args.directory, args.csv)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            sys.exit(f"BLOCKED: {error}")


if __name__ == "__main__":
    main()
