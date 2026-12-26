from dataclasses import dataclass
from pathlib import Path
import subprocess

from ...contracts import Failure, Result, Success
from ..git import GIT_FAILURE, REMOTE, REVISION, TIP, UpdateError, git


@dataclass(frozen=True, slots=True)
class FetchMainRequest:
    directory: Path
    reviewed_revision: str | None


class FetchMainUseCase:
    def Execute(self, request: FetchMainRequest) -> Result[str]:
        # Fetch the official branch into an isolated bare repository
        try:
            latest = self._fetch(request.directory)
        except UpdateError as error:
            return Failure(str(error))
        except (OSError, subprocess.SubprocessError):
            return Failure(GIT_FAILURE)

        # Pin installs to the revision the user actually reviewed
        if not REVISION.fullmatch(latest):
            return Failure("Could not verify the published revision.")

        if request.reviewed_revision is not None and request.reviewed_revision != latest:
            return Failure("Main changed since the last check. Check again to review the new version.")

        return Success(latest)

    def _fetch(self, directory: Path) -> str:
        git(directory, "init", "--bare", "--quiet", "--template=")

        if git(directory, "ls-remote", "--get-url", REMOTE) != REMOTE:
            raise UpdateError("Git redirected the update repository. Check your Git settings.")

        git(directory, "fetch", "--quiet", "--no-auto-gc", "--no-tags", "--no-recurse-submodules",
            "--no-write-fetch-head", REMOTE, "refs/heads/main:" + TIP, protocol="https")

        return git(directory, "rev-parse", "--verify", TIP + "^{commit}")
