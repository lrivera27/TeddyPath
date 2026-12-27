"""Translate editor actions and keep this window's library snapshot current."""
from dataclasses import dataclass
from pathlib import Path

from ..contracts import Failure
from ..skills.definition import Definition
from ..skills.plan_skill.plan_skill_use_case import PlanSkillUseCase, SkillPlan
from .board import arrange, preview, preview_target
from .browse import BrowseLibraryUseCase, BrowseRequest
from .commit_change.commit_change_use_case import CommitChangeRequest, CommitChangeUseCase, CommittedChange
from .configure_folder import ConfigureFolderRequest, ConfigureFolderUseCase
from .factory import create_import_scripts_orchestrator, create_save_skill_orchestrator
from .import_scripts import ImportScriptsRequest
from .import_scripts_orchestrator import SyncSkillRequest
from .load_library import LoadLibraryUseCase
from .restore_version import NO_EDITS, RestoreVersionRequest, RestoreVersionUseCase
from .save_skill_orchestrator import SaveSkillRequest
from .shared.history import Checkpoint
from .shared.location import LibraryFiles, Location, location, saved_location
from .shared.records import LibrarySnapshot, Skill, pending
from .view import summary, view


@dataclass(frozen=True, slots=True)
class _DraftVersion:
    identity: int
    modified_ns: int
    size: int


def _draft_version(file: Path) -> _DraftVersion | None:
    try:
        info = file.stat()
    except FileNotFoundError:
        return None
    return _DraftVersion(info.st_ino, info.st_mtime_ns, info.st_size)


class Library:
    def __init__(self, directory: Path) -> None:
        files = LibraryFiles(directory)
        self.config = files.config
        self.file = files.drafts
        self._loader = LoadLibraryUseCase()
        self._version = _draft_version(self.file)
        self._snapshot = self._load(files)
        self._plan = PlanSkillUseCase()
        self._commit = CommitChangeUseCase()

    def _load(self, files: LibraryFiles) -> LibrarySnapshot:
        # Capture the revision shared by this session's reads and writes
        loaded = self._loader.Execute(files)
        if isinstance(loaded, Failure):
            raise loaded.cause or ValueError(loaded.reason)

        return loaded.value

    def _refresh_drafts(self) -> None:
        version = _draft_version(self.file)
        if version == self._version and (version is None) == (self._snapshot.contents is None):
            return
        self._snapshot = self._load(self._snapshot.files)
        self._version = version

    @property
    def skills(self) -> list[Skill]:
        return self._snapshot.skills

    def saved_location(self) -> str | None:
        return saved_location(self.config)

    def configure(self, value: object) -> Path:
        if not isinstance(value, str):
            raise ValueError("Choose an existing folder.")

        request = ConfigureFolderRequest(self.config, value)
        configure = ConfigureFolderUseCase()
        # Share the folder preference with all entry points
        configured = configure.Execute(request)
        if isinstance(configured, Failure):
            raise configured.cause or ValueError(configured.reason)

        return configured.value

    def browse(self, value: object, folder: str | None = None) -> dict[str, object]:
        if folder is None:
            self._refresh_drafts()
        request = BrowseRequest(location(value), self.skills, folder, self.file.parent)
        browse = BrowseLibraryUseCase()
        # List the selected library or open an external copy
        listing = browse.Execute(request)
        if isinstance(listing, Failure):
            raise listing.cause or ValueError(listing.reason)

        return listing.value

    def plan(self, skill: Definition) -> SkillPlan:
        # Use the same validation and rendering as publication
        planned = self._plan.Execute(skill)
        if isinstance(planned, Failure):
            raise planned.cause or ValueError(planned.reason)

        return planned.value

    def test_board(self, data: dict[str, object]) -> Skill:
        """Resolve a saved board by identity, never by a test file's path or source."""
        selected = location(self.saved_location())
        self._refresh_drafts()
        current = self._find(selected.project, data.get("id"))
        if current["revision"] != data.get("revision") or current["index"] is not None:
            raise ValueError("The saved board changed. Reopen it before testing.")
        return current

    def change(self, action: str, data: dict[str, object]) -> dict[str, object]:
        selected = location(self.saved_location())
        if action == "create":
            return self._create(selected, data)

        if action == "inspect":
            self._refresh_drafts()
        current = self._find(selected.project, data.get("id"))
        if action == "inspect" and data.get("since") == current["revision"]:
            return {"revision": current["revision"]}
        if action == "inspect":
            return view(current)
        if current["revision"] != data.get("revision"):
            raise ValueError("Skill changed. Reload before saving.")

        if action == "history":
            return {"entries": current["history"]}
        if action == "files":
            return self._files(current)
        if action == "sync":
            return self._sync(selected.root, current, data.get("label", ""))
        if action == "save" and current["index"] is None:
            return self._save(selected, current, data)

        return self._board_change(action, current, data)

    def _create(self, selected: Location, data: dict[str, object]) -> dict[str, object]:
        if "project" in data and location(data["project"]).project != selected.project:
            raise ValueError("The folder has changed. Reload before saving.")

        return self._save(selected, None, data)

    def _find(self, project: str, selected: object) -> Skill:
        for skill in self.skills:
            if skill["id"] == selected and skill["project"] == project:
                return skill

        raise ValueError("Skill not found in the selected folder.")

    def _files(self, current: Skill) -> dict[str, object]:
        plan = self.plan(current)
        contents = {name: data.decode("utf-8") for name, data in plan.files.items()}
        return {**summary(plan), "contents": contents}

    def _sync(self, root: Path, current: Skill, label: object) -> dict[str, object]:
        installed = current.get("installed")
        if installed is None or pending(current) or current["index"] is not None:
            raise ValueError("Open the saved version before importing implementations.")
        if "manifest" not in installed:
            raise ValueError("No saved file list.")

        folder = root / installed["slug"]
        scripts = ImportScriptsRequest(folder, current)
        request = SyncSkillRequest(self._snapshot, scripts, Checkpoint(label, "Imported Python scripts"))
        import_scripts_orchestrator = create_import_scripts_orchestrator()

        # Accept the handoff only after the complete plan passes validation
        imported = import_scripts_orchestrator.Orchestrate(request)
        if isinstance(imported, Failure):
            raise imported.cause or ValueError(imported.reason)

        return self._accept(imported.value)

    def _save(self, selected: Location, current: Skill | None, data: dict[str, object]) -> dict[str, object]:
        request = SaveSkillRequest.from_fields(self._snapshot, selected, current, data)
        save_skill_orchestrator = create_save_skill_orchestrator()

        # Commit the new draft and any files as one change
        saved = save_skill_orchestrator.Orchestrate(request)
        if isinstance(saved, Failure):
            raise saved.cause or ValueError(saved.reason)

        return self._accept(saved.value)

    def _board_change(self, action: str, current: Skill, data: dict[str, object]) -> dict[str, object]:
        index = current["index"]
        if action == "edit":
            return self._store(preview(current, None))
        if action == "complete" and index is not None:
            target = preview_target(current, index, data.get("result"))
            return self._store(preview(current, target))
        if index is not None:
            raise ValueError("This action is unavailable at the current step.")

        if action == "start":
            self.plan(current)
            return self._store(preview(current, 0))
        if action == "layout":
            return self._store(arrange(current, data))
        if action == "restore":
            return self._restore(current, data)

        raise ValueError("This action is unavailable at the current step.")

    def _restore(self, current: Skill, data: dict[str, object]) -> dict[str, object]:
        version = data.get("version")
        if type(version) is not int:
            raise ValueError("Choose an existing version.")
        names = self._snapshot.other_names(current["project"], current)
        request = RestoreVersionRequest(current, version, data.get("working", NO_EDITS), names)
        restore = RestoreVersionUseCase()
        # Preserve the working board and restore the requested revision
        restored = restore.Execute(request)
        if isinstance(restored, Failure):
            raise restored.cause or ValueError(restored.reason)

        return self._store(restored.value)

    def _store(self, skill: Skill) -> dict[str, object]:
        request = CommitChangeRequest(self._snapshot, skill)
        # Save board-only changes without touching the installed files
        committed = self._commit.Execute(request)
        if isinstance(committed, Failure):
            raise committed.cause or ValueError(committed.reason)

        return self._accept(committed.value)

    def _accept(self, committed: CommittedChange) -> dict[str, object]:
        self._snapshot = committed.library
        result = view(committed.skill)
        if committed.destination is not None:
            result["destination"] = str(committed.destination)

        return result
