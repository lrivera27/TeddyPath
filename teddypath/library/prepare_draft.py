from dataclasses import dataclass
from uuid import uuid4

from ..contracts import Failure, Result, Success
from ..skills.definition import Problem, definition, slug_for
from .shared.alternates import alternate_text
from .shared.history import board_settings, layout
from .shared.records import Skill


@dataclass(frozen=True, slots=True)
class PrepareDraftRequest:
    project: str
    current: Skill | None
    fields: dict[str, object]
    other_names: frozenset[str]


class PrepareDraftUseCase:
    def Execute(self, request: PrepareDraftRequest) -> Result[Skill]:
        # Reserve the display name before validating the board or planning files
        try:
            draft = self._identity(request)
        except ValueError as error:
            return Failure.from_error(error)

        if draft["name"].casefold() in request.other_names:
            return Failure.from_error(Problem("Choose a different skill name.", "name"))

        # Retain the board settings and the original installation identity
        try:
            prepared = self._arrange(draft, request.fields)
        except ValueError as error:
            return Failure.from_error(error)

        return Success(prepared)

    def _identity(self, request: PrepareDraftRequest) -> Skill:
        revision = str(uuid4())
        current = request.current
        if current is None:
            return {
                **definition(request.fields), "id": str(uuid4()), "revision": revision,
                "index": None, "project": request.project, "history": [],
            }

        fields = definition({**current, **request.fields})
        return {**current, **fields, "revision": revision}

    def _arrange(self, draft: Skill, fields: dict[str, object]) -> Skill:
        prepared: Skill = {**draft, **board_settings(draft, fields)}
        count = len(draft["steps"])
        if fields.get("layout") is not None:
            prepared["layout"] = layout(fields["layout"], count)
        if len(prepared.get("layout", [])) != count:
            prepared.pop("layout", None)

        saved = prepared.pop("alternates", [])
        alternates = alternate_text(fields.get("alternates", saved), draft["steps"])
        if alternates:
            prepared["alternates"] = alternates

        previous = draft.get("installed")
        if previous is not None and slug_for(draft["name"]) != previous["slug"]:
            raise Problem("Create a new skill to change its folder name.", "name")

        return prepared
