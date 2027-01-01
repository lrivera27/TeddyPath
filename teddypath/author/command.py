from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import sys

from ..contracts import Failure, Result, Success
from ..library.browse import BrowseLibraryUseCase, BrowseRequest
from ..library.configure_folder import ConfigureFolderRequest, ConfigureFolderUseCase
from ..library.factory import create_save_skill_orchestrator
from ..library.load_library import LoadLibraryUseCase
from ..library.rebuild import rebuild_board
from ..library.save_skill_orchestrator import SaveSkillOrchestrator, SaveSkillRequest
from ..library.shared.location import LibraryFiles, Location, location, saved_location
from ..library.shared.records import LibrarySnapshot, Skill
from ..runner import paths_directory, profile
from .append_steps import AppendStepsRequest, AppendStepsUseCase
from .arguments import Arguments, parse_arguments
from .read_steps import ReadStepsUseCase, SingleStep


@dataclass(frozen=True, slots=True)
class AuthorCommand:
    directory: Path
    configure_folder: ConfigureFolderUseCase
    load_library: LoadLibraryUseCase
    browse_library: BrowseLibraryUseCase
    read_steps: ReadStepsUseCase
    append_steps: AppendStepsUseCase
    save_skill_orchestrator: SaveSkillOrchestrator

    @classmethod
    def create(cls) -> "AuthorCommand":
        return cls(
            profile(), ConfigureFolderUseCase(), LoadLibraryUseCase(), BrowseLibraryUseCase(),
            ReadStepsUseCase(), AppendStepsUseCase(), create_save_skill_orchestrator(),
        )

    def run(self, argv: list[str], *, prog: str = "python -m teddypath") -> int:
        try:
            args = parse_arguments(argv, prog)
            result = self._dispatch(args)
        except (OSError, ValueError) as error:
            result = Failure.from_error(error)
        except Exception:
            logging.exception("Unexpected failure in the authoring command")
            result = Failure("Could not complete the authoring request.")

        return self._report(result)

    def _dispatch(self, args: Arguments) -> Result[dict[str, object]]:
        files = LibraryFiles(self.directory)
        config = files.config
        if args.command == "configure":
            return self._configure(config, args.folder)

        selected = saved_location(config)
        if args.command == "config":
            root = str(location(selected).root) if selected is not None else None
            return Success({"file": str(config), "root": root, "paths": str(paths_directory())})

        if selected is None:
            return Failure("Choose a skills folder first with configure FOLDER or in the editor.")

        folder = location(selected)

        # Resolve the selected draft against the same snapshot that will be published
        loaded = self.load_library.Execute(files)

        if isinstance(loaded, Failure):
            return loaded

        if args.command == "list":
            request = BrowseRequest(folder, loaded.value.skills, None, self.directory)

            # Show editable drafts and recognized standalone copies
            return self.browse_library.Execute(request)

        return self._save(loaded.value, folder, args)

    def _configure(self, config: Path, folder: Path) -> Result[dict[str, object]]:
        request = ConfigureFolderRequest(config, "folder:" + os.path.abspath(folder))

        # Save the same folder selection that the desktop editor uses
        configured = self.configure_folder.Execute(request)

        if isinstance(configured, Failure):
            return configured

        return Success({"root": str(configured.value)})

    def _save(self, library: LibrarySnapshot, folder: Location, args: Arguments) -> Result[dict[str, object]]:
        if args.steps_file is not None and args.steps_file.suffix.lower() == ".toml":
            return self._rebuild(library, folder, args, args.steps_file)

        additions = self._additions(args)
        if isinstance(additions, Failure):
            return additions

        data: dict[str, object] = {"preview": args.draft}
        if args.model_invocable is not None:
            data["model_invocable"] = args.model_invocable

        if args.command == "create":
            data.update(name=args.name, description=args.description, steps=additions.value)
            return self._save_board(library, folder, None, data)

        request = AppendStepsRequest(library.skills, folder.project, args.name, additions.value)

        # Extend only the matching editable board
        change = self.append_steps.Execute(request)

        if isinstance(change, Failure):
            return change

        data.update(steps=change.value.steps, layout=change.value.layout)
        return self._save_board(library, folder, change.value.current, data)

    def _rebuild(self, library: LibrarySnapshot, folder: Location, args: Arguments, file: Path) -> Result[dict[str, object]]:
        if args.command != "create" or args.verify is not None or args.input is not None or args.output is not None:
            return Failure("Use create with --steps-file skill.toml to rebuild a complete board.")
        board = rebuild_board(file.read_text(encoding="utf-8-sig"))
        board["name"] = args.name
        if args.description:
            board["description"] = args.description
        if args.model_invocable is not None:
            board["model_invocable"] = args.model_invocable
        return self._save_board(library, folder, None, {**board, "preview": args.draft})

    def _additions(self, args: Arguments) -> Result[list[object]]:
        customized = args.verify is not None or args.input is not None or args.output is not None
        if args.step is not None and not customized:
            return Success(list(args.step))

        if args.steps_file is not None and not customized:
            # Read the complete batch before changing an existing board
            return self.read_steps.Execute(args.steps_file)

        if args.script is not None:
            content: str | Path = args.script
        elif args.step is not None and len(args.step) == 1:
            content = args.step[0]
        else:
            return Failure("Use --verify, --input and --output with one --step or --script.")

        step = SingleStep(content, args.verify, args.input, args.output)
        # Bundle the requested script, verifier and bindings into one step
        return self.read_steps.Execute(step)

    def _save_board(
        self,
        library: LibrarySnapshot,
        folder: Location,
        current: Skill | None,
        fields: dict[str, object],
    ) -> Result[dict[str, object]]:
        request = SaveSkillRequest.from_fields(library, folder, current, fields)

        # Save the validated draft or publish it through the editor's workflow
        saved = self.save_skill_orchestrator.Orchestrate(request)

        if isinstance(saved, Failure):
            return saved

        skill = saved.value.skill
        receipt: dict[str, object] = {
            "id": skill["id"], "name": skill["name"], "revision": skill["revision"], "count": len(skill["steps"]),
        }
        if saved.value.destination is not None:
            receipt["destination"] = str(saved.value.destination)

        return Success(receipt)

    def _report(self, result: Result[dict[str, object]]) -> int:
        if isinstance(result, Failure):
            print(json.dumps({"error": result.reason}), file=sys.stderr)
            return 1

        print(json.dumps(result.value))
        return 0
