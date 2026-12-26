from dataclasses import dataclass
from typing import Final

from ..contracts import Failure, Result, Success
from ..library.shared.history import Position
from ..library.shared.records import Skill


# Card width plus horizontal spacing in board.js
CARD_PITCH_PX: Final = 336


@dataclass(frozen=True, slots=True)
class AppendStepsRequest:
    skills: list[Skill]
    project: str
    name: str
    additions: list[object]


@dataclass(frozen=True, slots=True)
class AppendedBoard:
    current: Skill
    steps: list[object]
    layout: list[Position] | None


class AppendStepsUseCase:
    def Execute(self, request: AppendStepsRequest) -> Result[AppendedBoard]:
        # Resolve a display name only inside the selected project
        current = self._find(request)
        if current is None:
            return Failure("No editable skill with that name in the selected folder. Use list to see drafts.")
        if current["index"] is not None:
            return Failure("End the preview in TeddyPath before appending steps.")

        # Extend the ordered steps without disturbing manually arranged cards
        steps = [*current["steps"], *request.additions]
        positions = current.get("layout")
        if positions:
            positions = self._extend(positions, len(request.additions))

        return Success(AppendedBoard(current, steps, positions))

    def _find(self, request: AppendStepsRequest) -> Skill | None:
        name = request.name.strip().casefold()
        for skill in request.skills:
            if skill["project"] == request.project and skill["name"].casefold() == name:
                return skill

        return None

    def _extend(self, positions: list[Position], count: int) -> list[Position]:
        right = max(point["x"] for point in positions)
        y = positions[-1]["y"]
        extra: list[Position] = [{"x": right + CARD_PITCH_PX * i, "y": y} for i in range(1, count + 1)]
        return [*positions, *extra]
