from dataclasses import dataclass
from typing import Final
from uuid import uuid4

from ..contracts import Failure, Result, Success
from .shared.history import read_draft, record
from .shared.records import Skill


NO_EDITS: Final = object()


@dataclass(frozen=True, slots=True)
class RestoreVersionRequest:
    skill: Skill
    version: int
    working: object
    other_names: frozenset[str]


class RestoreVersionUseCase:
    def Execute(self, request: RestoreVersionRequest) -> Result[Skill]:
        # Choose the saved board before recording any additional history
        history = request.skill["history"]
        if not 1 <= request.version <= len(history):
            return Failure("Choose an existing version.")

        target = history[request.version - 1]["draft"].copy()

        # Preserve both the stored board and any unsaved editor changes
        history = record(history, request.skill, "Board before restore")
        edits = request.working
        if edits is not NO_EDITS and not isinstance(edits, dict):
            return Failure("Invalid working draft.")

        if isinstance(edits, dict):
            try:
                working = read_draft(edits)
            except ValueError as error:
                return Failure.from_error(error)
            history = record(history, working, "Unsaved edits before restore")

        # Restore editable fields without changing the installation or identity
        skill = request.skill.copy()
        if "installed" in skill:
            target["name"] = skill["name"]

        if target["name"].casefold() in request.other_names:
            return Failure("Choose a different skill name.")

        skill.pop("layout", None)
        skill.pop("alternates", None)
        skill.update(target)
        skill["revision"] = str(uuid4())
        skill["history"] = record(history, skill, f"Restored version {request.version}", named=True)
        return Success(skill)
