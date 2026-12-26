from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import subprocess
from typing import Final
from zipfile import ZipFile

from ...contracts import Failure, Result, Success
from ..archive import ARCHIVE_FAILURE, INVALID_ARCHIVE, release_archive
from ..git import GIT_FAILURE, TIP, UpdateError, git


RECENT_BUILDS: Final = 32
MAX_SUBJECT_CHARS: Final = 240


@dataclass(frozen=True, slots=True)
class Release:
    state: str
    current: str = ""
    latest: str = ""
    subject: str = ""
    reopen: str = ""


@dataclass(frozen=True, slots=True)
class CompareReleaseRequest:
    directory: Path
    current: str
    latest: str
    archive: bytes | None


class CompareReleaseUseCase:
    def Execute(self, request: CompareReleaseRequest) -> Result[Release]:
        # Confirm the installed bytes before trusting a portable build's revision
        try:
            current = self._identify(request)
        except UpdateError as error:
            return Failure(str(error))
        except (OSError, subprocess.SubprocessError):
            return Failure(GIT_FAILURE)
        except INVALID_ARCHIVE:
            return Failure(ARCHIVE_FAILURE)

        if not current:
            return Success(Release("unrecognized"))

        if current == request.latest:
            return Success(Release("current", current, request.latest))

        # Only offer descendants of this build
        try:
            release = self._compare(request.directory, current, request.latest)
        except UpdateError as error:
            return Failure(str(error))
        except (OSError, subprocess.SubprocessError):
            return Failure(GIT_FAILURE)

        return Success(release)

    def _identify(self, request: CompareReleaseRequest) -> str:
        if request.archive is None:
            return request.current

        if request.current:
            expected = release_archive(request.directory, request.current)
            return request.current if self._matches(request.archive, expected) else ""

        history = git(request.directory, "rev-list", "--first-parent", f"--max-count={RECENT_BUILDS}", TIP)

        for commit in history.splitlines():
            try:
                expected = release_archive(request.directory, commit)
            except (subprocess.CalledProcessError, ValueError, SyntaxError):
                continue

            if self._matches(request.archive, expected):
                return commit

        return ""

    def _matches(self, installed: bytes, expected: bytes) -> bool:
        with ZipFile(BytesIO(installed)) as app, ZipFile(BytesIO(expected)) as release:
            if sorted(app.namelist()) != sorted(release.namelist()):
                return False

            for item in release.infolist():
                if app.getinfo(item.filename).file_size != item.file_size:
                    return False

                if app.read(item.filename) != release.read(item):
                    return False

        return True

    def _compare(self, directory: Path, current: str, latest: str) -> Release:
        try:
            git(directory, "merge-base", "--is-ancestor", current, latest)
        except subprocess.CalledProcessError:
            return Release("different", current, latest)

        subject = git(directory, "log", "-1", "--no-notes", "--no-show-signature", "--format=%s", latest)

        return Release("available", current, latest, subject[:MAX_SUBJECT_CHARS])
