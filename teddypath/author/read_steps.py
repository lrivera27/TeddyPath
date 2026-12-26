from dataclasses import dataclass
import json
from pathlib import Path

from ..contracts import Failure, Result, Success
from ..skills.definition import Fields


@dataclass(frozen=True, slots=True)
class SingleStep:
    content: str | Path
    verify: Path | None
    inputs: list[str] | None
    output: str | None


class ReadStepsUseCase:
    def Execute(self, request: Path | SingleStep) -> Result[list[object]]:
        # Load the selected source as data and leave skill-wide validation to the planner
        try:
            if isinstance(request, Path):
                return self._batch(request)

            return Success([self._single(request)])
        except (ValueError, OSError) as error:
            return Failure.from_error(error)

    def _batch(self, path: Path) -> Result[list[object]]:
        entries: object = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(entries, list) or not entries:
            return Failure("Provide a nonempty JSON array of steps.")

        return Success(entries)

    def _single(self, request: SingleStep) -> Fields:
        step: Fields = {}
        if isinstance(request.content, Path):
            step["script"] = request.content.read_text(encoding="utf-8-sig")
        else:
            step["instruction"] = request.content

        if request.verify is not None:
            step["verify"] = request.verify.read_text(encoding="utf-8-sig")
        if request.inputs is not None:
            step["inputs"] = request.inputs
        if request.output is not None:
            step["output"] = request.output

        return step
