from dataclasses import dataclass
from pathlib import Path
from typing import Final

from ..contracts import Failure, Result, Success
from ..skills.definition import Step, fields_for
from ..skills.discover import discover
from .shared.location import Location
from .shared.records import Skill, mode, pending
from .suites import suite_count


PREVIEW_STEPS: Final = 3


def _step_kind(step: Step) -> str:
    fields = fields_for(step)
    if "script" in fields or "brief" in fields:
        return "script"
    if "python" in fields:
        return "python"
    return "instruction"


@dataclass(frozen=True, slots=True)
class BrowseRequest:
    location: Location
    skills: list[Skill]
    folder: str | None
    profile: Path


class BrowseLibraryUseCase:
    def Execute(self, request: BrowseRequest) -> Result[dict[str, object]]:
        # Recognize complete installations in the chosen folder
        try:
            copies = discover(request.location.root)
        except OSError as error:
            return Failure.from_error(error)

        if request.folder is not None and request.folder not in copies:
            return Failure("Skill not found.")

        if request.folder is not None:
            return Success({"text": copies[request.folder]})

        # Keep foreign copies separate from the editable boards
        return Success(self._listing(request, copies))

    def _listing(self, request: BrowseRequest, copies: dict[str, str]) -> dict[str, object]:
        external = set(copies)
        items: list[dict[str, object]] = []
        for skill in request.skills:
            if skill["project"] != request.location.project:
                continue
            previous = skill.get("installed")
            installed = previous is not None and previous["slug"] in copies
            if previous is not None:
                external.discard(previous["slug"])

            index = skill["index"]
            items.append(dict(id=skill["id"], name=skill["name"], count=len(skill["steps"]),
                              test_count=suite_count(request.profile, skill["project"], skill["id"]),
                              kinds=[_step_kind(step) for step in skill["steps"][:PREVIEW_STEPS]],
                              mode=mode(skill), step=None if index is None else index + 1,
                              description=skill["description"], model_invocable=skill["model_invocable"],
                              installed=installed, pending=pending(skill)))
        return {"root": str(request.location.root), "items": items, "external": sorted(external)}
