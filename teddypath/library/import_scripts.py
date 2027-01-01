from dataclasses import dataclass
import hashlib
from pathlib import Path
from uuid import uuid4

from ..contracts import Failure, Result, Success
from ..shared.files import linked
from ..skills.definition import MAX_SCRIPT_BYTES, Step, fields_for, script_folder, section_folders
from .shared.alternates import AlternateText
from .shared.manifest import matches
from .shared.records import Skill


@dataclass(frozen=True, slots=True)
class ImportScriptsRequest:
    folder: Path
    skill: Skill


@dataclass(frozen=True, slots=True)
class Implementations:
    steps: list[Step]
    manifest: dict[str, str]


class ImportScriptsUseCase:
    def Execute(self, request: ImportScriptsRequest) -> Result[Skill]:
        # Read only the scripts specified by the agent handoff
        installed = request.skill["installed"]
        try:
            completed = _read(request.folder, request.skill["steps"], installed["manifest"])
        except (ValueError, OSError) as error:
            return Failure.from_error(error)

        # Keep each original brief available when its implementation becomes active
        skill = request.skill.copy()
        skill["alternates"] = self._retain_briefs(request.skill)
        skill.update(steps=completed.steps, revision=str(uuid4()))
        skill["installed"] = {**installed, "steps": completed.steps, "manifest": completed.manifest}
        return Success(skill)

    def _retain_briefs(self, skill: Skill) -> list[AlternateText]:
        saved = skill.get("alternates", [])
        result: list[AlternateText] = []
        for i, step in enumerate(skill["steps"]):
            other: AlternateText = saved[i].copy() if saved else {}
            fields = fields_for(step)
            if "brief" in fields:
                # The previous checkpoint still holds any earlier hand-written Python.
                other.pop("script", None)
                other["brief"] = fields["brief"]
            result.append(other)
        return result


def _read(folder: Path, steps: list[Step], manifest: dict[str, str]) -> Implementations:
    """Accept only the missing implementation files. Leave the installed tree untouched."""
    scripts = folder / "scripts"
    if not folder.is_dir() or linked(folder) or not scripts.is_dir() or linked(scripts):
        raise ValueError("Expected a regular skill and scripts folder.")
    updated = manifest.copy()
    result = steps.copy()
    folders = section_folders(steps)
    for i, step in enumerate(steps):
        fields = fields_for(step).copy()
        if "brief" not in fields:
            continue
        directory = script_folder(folders, i)
        # Earlier section drafts issued their unfinished briefs in the flat scripts folder.
        if directory != "scripts" and f"{directory}/GUIDE.md" not in manifest:
            directory = "scripts"
        name = f"{directory}/step-{i+1}.py"
        file = folder / name
        if (not file.parent.is_dir() or linked(file.parent) or not file.is_file()
                or linked(file) or file.stat().st_size > MAX_SCRIPT_BYTES):
            raise ValueError(f"Expected {name} up to 64 KiB. Ask your agent to finish REFINE.md first.")
        data = file.read_bytes()
        updated[name] = hashlib.sha256(data).hexdigest()
        del fields["brief"]
        fields["script"] = data.decode("utf-8")
        result[i] = fields
    if updated == manifest or not matches(folder, updated):
        raise ValueError("Expected only new scripts listed in REFINE.md. Check the folder for other changes.")
    return Implementations(result, updated)
