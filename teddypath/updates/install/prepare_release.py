from dataclasses import dataclass
from pathlib import Path
import subprocess

from ...contracts import Failure, Result, Success
from ..archive import ARCHIVE_FAILURE, INVALID_ARCHIVE, release_archive
from ..git import GIT_FAILURE, UpdateError


@dataclass(frozen=True, slots=True)
class PrepareReleaseRequest:
    directory: Path
    current: str
    reviewed_from: str
    latest: str


class PrepareReleaseUseCase:
    def Execute(self, request: PrepareReleaseRequest) -> Result[bytes]:
        # The source revision must still match the reviewed comparison
        if request.current != request.reviewed_from:
            return Failure("This build changed. Check again before updating.")

        # Verify every candidate file before changing a checkout or a portable app
        try:
            app = release_archive(request.directory, request.latest)
        except UpdateError as error:
            return Failure(str(error))
        except (OSError, subprocess.SubprocessError):
            return Failure(GIT_FAILURE)
        except INVALID_ARCHIVE:
            return Failure(ARCHIVE_FAILURE)

        return Success(app)
