from dataclasses import dataclass
from pathlib import Path
import subprocess
from typing import Final

from ...contracts import Failure, Result, Success
from ..checkout import source_revision
from ..git import GIT_FAILURE, TIP, UpdateError, git
from .restart import restart


PENDING_OPERATIONS: Final = (
    "index.lock", "MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD", "rebase-apply",
    "rebase-merge", "sequencer", "BISECT_LOG",
)


@dataclass(frozen=True, slots=True)
class AdvanceCheckoutRequest:
    entry: Path
    directory: Path
    current: str
    latest: str
    restart: bool


class AdvanceCheckoutUseCase:
    def Execute(self, request: AdvanceCheckoutRequest) -> Result[str | None]:
        # Fetch only from the verified repository and fast-forward a clean main
        try:
            self._advance(request)
        except UpdateError as error:
            return Failure(str(error))
        except (OSError, subprocess.SubprocessError):
            return Failure(GIT_FAILURE)

        # Keep a verified checkout installed even if reopening needs a manual launch
        if not request.restart:
            return Success(None)

        address = restart(request.entry)

        return Success(address)

    def _advance(self, request: AdvanceCheckoutRequest) -> None:
        root = request.entry.parent
        self._require_clean_main(root, request.current)
        git(root, "fetch", "--no-tags", "--no-auto-gc", "--no-write-fetch-head", "--no-recurse-submodules",
            str(request.directory), TIP, protocol="file")
        self._require_clean_main(root, request.current)
        git(root, "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", "--no-edit", request.latest)

        if git(root, "rev-parse", "--verify", "HEAD") != request.latest:
            raise UpdateError("Could not confirm the new checkout. Inspect main before retrying.")

        try:
            git(root, "update-ref", "refs/remotes/origin/main", request.latest, request.current)
        except (OSError, subprocess.SubprocessError):
            # Another Git client may have advanced the tracking ref
            return

    def _require_clean_main(self, root: Path, revision: str) -> None:
        if not revision or source_revision(root) != revision:
            raise UpdateError("Use the original TeddyPath main checkout. Reopen the app if its revision changed.")

        if any((root / ".git" / item).exists() for item in PENDING_OPERATIONS):
            raise UpdateError("Finish the Git operation in the TeddyPath checkout before updating.")

        if git(root, "status", "--porcelain", "--untracked-files=normal"):
            raise UpdateError("TeddyPath has local edits. Commit or move them before updating. Nothing was overwritten.")
