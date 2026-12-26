from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from ...contracts import Failure, Result, Success
from ...shared.files import write_json
from ..shared.history import Checkpoint, checkpoint
from ..shared.location import location, saved_location
from ..shared.locking import saving
from ..shared.records import LibrarySnapshot, Skill
from .publication import ExportFolder, Publication, installation


@dataclass(frozen=True, slots=True)
class CommitChangeRequest:
    library: LibrarySnapshot
    skill: Skill
    checkpoint: Checkpoint | None = None
    publication: Publication | None = None


@dataclass(frozen=True, slots=True)
class CommittedChange:
    library: LibrarySnapshot
    skill: Skill
    destination: Path | None


class CommitChangeUseCase:
    def Execute(self, request: CommitChangeRequest) -> Result[CommittedChange]:
        # Build a replacement snapshot without modifying the live session
        try:
            destination = request.publication.destination() if request.publication is not None else None
            skill = self._record(request)
            updated = self._replace(request.library.skills, skill)
        except (ValueError, OSError) as error:
            return Failure.from_error(error)

        # Keep the published files reversible until the draft is durable
        try:
            library = self._write(request, updated, destination)
        except (OSError, ValueError) as error:
            return Failure.from_error(error)

        return Success(CommittedChange(library, skill, destination))

    def _record(self, request: CommitChangeRequest) -> Skill:
        skill = request.skill.copy()
        if request.checkpoint is not None:
            skill["history"] = checkpoint(skill["history"], skill, request.checkpoint)

        publication = request.publication
        if publication is None or isinstance(publication.target, ExportFolder):
            return skill

        skill["installed"] = {
            "name": skill["name"], "description": skill["description"], "model_invocable": skill["model_invocable"],
            "steps": skill["steps"], "slug": publication.plan.slug, "manifest": publication.manifest,
        }
        return skill

    def _replace(self, skills: list[Skill], skill: Skill) -> list[Skill]:
        updated = skills.copy()
        for index, previous in enumerate(skills):
            if previous["project"] == skill["project"] and previous["id"] == skill["id"]:
                updated[index] = skill
                return updated

        updated.append(skill)
        return updated

    def _write(self, request: CommitChangeRequest, updated: list[Skill], destination: Path | None) -> LibrarySnapshot:
        files = request.library.files
        file = files.drafts
        publication = request.publication
        publish = installation(destination, publication, request.skill) if (
            destination is not None and publication is not None
        ) else nullcontext()

        with saving(files.directory):
            selected = location(saved_location(files.config))
            if selected.project != request.skill["project"]:
                raise ValueError("The folder has changed. Reload before saving.")

            latest = file.read_bytes() if file.exists() else None
            if latest != request.library.contents:
                raise ValueError("Library changed in another session. Reopen TeddyPath.")

            with publish:
                contents = write_json(file, {"skills": updated})

        return LibrarySnapshot(files, contents, updated)
