from dataclasses import dataclass
from pathlib import Path

from ..contracts import Failure, Result, Success
from ..shared.files import write_json
from ..skills.discover import discover
from .shared.location import location
from .shared.locking import saving


@dataclass(frozen=True, slots=True)
class ConfigureFolderRequest:
    file: Path
    selection: str


class ConfigureFolderUseCase:
    def Execute(self, request: ConfigureFolderRequest) -> Result[Path]:
        # Confirm the selection can be browsed before changing anything
        if not request.selection.startswith("folder:"):
            return Failure("Choose an existing folder.")

        try:
            folder = location(request.selection)
            discover(folder.root)
        except (ValueError, OSError) as error:
            return Failure.from_error(error)

        # Persist the resolved root for both the terminal and editor
        try:
            with saving(request.file.parent):
                write_json(request.file, {"type": "folder", "path": str(folder.root)})
        except (OSError, ValueError) as error:
            return Failure.from_error(error)

        return Success(folder.root)
