from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
import hashlib
import logging
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from typing import Iterator

from ...skills.legacy import legacy_manifest
from ...skills.plan_skill.plan_skill_use_case import SkillPlan
from ..shared.location import location
from ..shared.manifest import matches
from ..shared.records import Skill


@dataclass(frozen=True, slots=True)
class ExportFolder:
    selection: object

    def resolve(self) -> Path:
        if not isinstance(self.selection, str) or not self.selection.startswith("folder:"):
            raise ValueError("Choose a folder for the exported copy.")

        return location(self.selection).root


@dataclass(frozen=True)
class Publication:
    target: Path | ExportFolder
    plan: SkillPlan

    @cached_property
    def manifest(self) -> dict[str, str]:
        return {name: hashlib.sha256(data).hexdigest() for name, data in self.plan.files.items()}

    def destination(self) -> Path:
        parent = self.target.resolve() if isinstance(self.target, ExportFolder) else self.target
        return parent / self.plan.slug

    def previous_manifest(self, skill: Skill) -> dict[str, str] | None:
        previous = skill.get("installed")
        if isinstance(self.target, ExportFolder) or previous is None:
            return None

        if "manifest" in previous:
            return previous["manifest"]

        return legacy_manifest(previous)


@contextmanager
def installation(destination: Path, publication: Publication, skill: Skill) -> Iterator[None]:
    """Keep the old folder until both the files and the draft have been saved."""
    root = destination.parent
    plan = publication.plan
    previous = publication.previous_manifest(skill)
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".stage-") as temp:
        stage = Path(temp)
        for relative, data in plan.files.items():
            file = stage / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        if not matches(stage, publication.manifest):
            raise ValueError("Could not verify the new skill.")
        backup = stage.with_name(".previous-" + stage.name)
        occupied = destination.exists() or destination.is_symlink()
        if occupied and not matches(destination, previous):
            raise ValueError("Folder already exists or has external edits. Nothing was replaced.")
        if occupied:
            destination.rename(backup)
        try:
            if backup.exists() and not matches(backup, previous):
                raise ValueError("Files changed during save.")
            stage.rename(destination)
            try:
                yield
            except BaseException:
                destination.rename(stage)
                raise
        except BaseException:
            if backup.exists():
                backup.rename(destination)
            raise
        if backup.exists():
            _discard_backup(backup)


def _discard_backup(backup: Path) -> None:
    # Both writes are durable. A cleanup error must not make the session retry a completed save.
    try:
        rmtree(backup)
    except OSError as error:
        logging.warning("The skill was saved, but the previous copy could not be removed at %s. %s", backup, error)
