"""Command-line access to the same drafts and publication workflow as the editor."""
import argparse
import json
import os
from pathlib import Path
import sys
from typing import Final

from .definition import Fields
from .library import Library, Skill, location, profile
from .runner import paths_directory


# Card width plus horizontal spacing in board.js.
CARD_PITCH_PX: Final = 336


def _arguments(argv: list[str], prog: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog=prog, description="Author TeddyPath skills in the selected library.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("config", help="Locate the library settings and local skill paths.")
    setup = commands.add_parser("configure", help="Select an existing skills folder for the CLI and editor.")
    setup.add_argument("folder", type=Path)
    commands.add_parser("list", help="List drafts and read-only copies in the selected folder.")
    create = commands.add_parser("create", help="Create a new skill.")
    create.add_argument("--description", default="")
    append = commands.add_parser("append", help="Add steps to an editable skill by name.")
    for command in (create, append):
        command.add_argument("name")
        command.add_argument("--model-invocable", action=argparse.BooleanOptionalAction,
                             help="Allow automatic selection. Use --no-model-invocable for explicit requests only.")
        steps = command.add_mutually_exclusive_group(required=True)
        steps.add_argument("--step", action="append", help="Model instruction. Repeat for multiple steps.")
        steps.add_argument("--script", type=Path, help="Bundle a Python file to run automatically.")
        steps.add_argument("--steps-file", type=Path, help="UTF-8 JSON array of editor steps.")
        command.add_argument("--verify", type=Path, help="Python check that must pass before advancing.")
        command.add_argument("--input", action="append", help="Input name, in argument order. Repeat as needed.")
        command.add_argument("--output", help="Save the result under this name for later steps.")
        command.add_argument("--draft", action="store_true", help="Validate and save only in the editor library.")
    return parser.parse_args(argv)


def _steps(args: argparse.Namespace) -> list[object]:
    path: Path | None = args.steps_file
    script: Path | None = args.script
    verifier: Path | None = args.verify
    inputs: list[str] | None = args.input
    output: str | None = args.output
    instructions: list[str] = args.step or []
    single = verifier is not None or inputs is not None or output is not None
    if single and script is None and len(instructions) != 1:
        raise ValueError("Use --verify, --input and --output with one --step or --script.")
    if path is not None:
        return _read_steps(path)
    if script is None and not single:
        return list(instructions)
    step: Fields = {}
    if script is not None:
        step["script"] = script.read_text(encoding="utf-8-sig")
    else:
        step["instruction"] = instructions[0]
    if verifier is not None:
        step["verify"] = verifier.read_text(encoding="utf-8-sig")
    if inputs is not None:
        step["inputs"] = inputs
    if output is not None:
        step["output"] = output
    return [step]


def _read_steps(path: Path) -> list[object]:
    entries: object = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("Provide a nonempty JSON array of steps.")
    return entries


def _editable(library: Library, project: str, name: str) -> Skill:
    for skill in library.skills:
        if skill["project"] != project or skill["name"].casefold() != name.strip().casefold():
            continue
        if skill["index"] is not None:
            raise ValueError("End the preview in TeddyPath before appending steps.")
        return skill
    raise ValueError("No editable skill with that name in the selected folder. Use list to see drafts.")


def _save(library: Library, project: str, args: argparse.Namespace) -> dict[str, object]:
    additions = _steps(args)
    data: dict[str, object] = {"project": project, "steps": additions, "preview": args.draft}
    model_invocable: bool | None = args.model_invocable
    if model_invocable is not None:
        data["model_invocable"] = model_invocable
    if args.command == "create":
        data.update(name=args.name, description=args.description)
        return library.change("create", data)

    current = _editable(library, project, args.name)
    data.update(id=current["id"], revision=current["revision"], steps=[*current["steps"], *additions])
    positions = current.get("layout")
    if positions:
        right = max(point["x"] for point in positions)
        y = positions[-1]["y"]
        extra = [{"x": right + CARD_PITCH_PX * i, "y": y} for i in range(1, len(additions) + 1)]
        data["layout"] = [*positions, *extra]
    return library.change("save", data)


def _dispatch(library: Library, args: argparse.Namespace) -> dict[str, object]:
    if args.command == "configure":
        folder: Path = args.folder
        root = Path(os.path.abspath(folder))
        library.configure("folder:" + str(root))
        return {"root": str(root)}

    selected = library.saved_location()
    if args.command == "config":
        root_path = location(selected)[1] if selected is not None else None
        return {"file": str(library.config), "root": str(root_path) if root_path else None,
                "paths": str(paths_directory())}
    if selected is None:
        raise ValueError("Choose a skills folder first with configure FOLDER or in the editor.")
    if args.command == "list":
        return library.browse(selected)
    project, _ = location(selected)
    result = _save(library, project, args)
    return {key: result[key] for key in ("id", "name", "revision", "count", "destination") if key in result}


def run(argv: list[str], *, prog: str = "python -m teddypath") -> int:
    args = _arguments(argv, prog)
    try:
        result = _dispatch(Library(profile()), args)
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0
