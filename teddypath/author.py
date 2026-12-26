"""Command-line access to the same drafts and publication workflow as the editor."""
import argparse
import json
import os
from pathlib import Path
import sys
from typing import Final

from .library import Library, Skill, location, profile


# Card width plus horizontal spacing in board.js.
CARD_PITCH_PX: Final = 336


def _arguments(argv: list[str], prog: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog=prog, description="Author TeddyPath skills in the selected library.")
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("configure", help="Select an existing skills folder for the CLI and editor.")
    setup.add_argument("folder", type=Path)
    commands.add_parser("list", help="List drafts and read-only copies in the selected folder.")
    create = commands.add_parser("create", help="Create a new skill.")
    create.add_argument("--description", default="")
    append = commands.add_parser("append", help="Add steps to an editable skill by name.")
    for command in (create, append):
        command.add_argument("name")
        steps = command.add_mutually_exclusive_group(required=True)
        steps.add_argument("--step", action="append", help="Model instruction. Repeat for multiple steps.")
        steps.add_argument("--steps-file", type=Path, help="UTF-8 JSON array of editor steps.")
        command.add_argument("--draft", action="store_true", help="Validate and save only in the editor library.")
    return parser.parse_args(argv)


def _steps(args: argparse.Namespace) -> list[object]:
    path: Path | None = args.steps_file
    if path is None:
        instructions: list[str] = args.step
        return list(instructions)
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
