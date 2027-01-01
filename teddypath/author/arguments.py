import argparse
from pathlib import Path


class Arguments(argparse.Namespace):
    command: str
    folder: Path
    name: str
    description: str
    draft: bool
    model_invocable: bool | None
    step: list[str] | None
    script: Path | None
    steps_file: Path | None
    verify: Path | None
    input: list[str] | None
    output: str | None


def parse_arguments(argv: list[str], prog: str) -> Arguments:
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
        steps.add_argument("--steps-file", type=Path, help="UTF-8 JSON array of steps, or skill.toml with create.")
        command.add_argument("--verify", type=Path, help="Python check that must pass before advancing.")
        command.add_argument("--input", action="append", help="Input name, in argument order. Repeat as needed.")
        command.add_argument("--output", help="Save the result under this name for later steps.")
        command.add_argument("--draft", action="store_true", help="Validate and save only in the editor library.")
    return parser.parse_args(argv, namespace=Arguments())
