"""Named offline tests belong to one local board, outside its publications and history."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from ..contracts import Failure, Result, Success
from ..runner import MAX_MOCK_BYTES, TestSuite
from ..shared.files import linked, replace_bytes
from .shared.locking import saving


def suite_file(profile: Path, project: str, identity: str) -> Path:
    key = hashlib.sha256(f"{project}\0{identity}".encode("utf-8")).hexdigest()
    return profile / "test-suites" / f"{key}.json"


@dataclass(frozen=True, slots=True)
class StoredSuite:
    version: str
    tests: list[object]


def read_suite(file: Path) -> StoredSuite:
    if file.parent.is_symlink() or file.parent.exists() and linked(file.parent):
        raise ValueError("Use a regular local test suite folder.")
    if file.is_symlink() or file.exists() and linked(file):
        raise ValueError("Cannot open a linked test suite.")
    if not file.exists():
        return StoredSuite("", [])
    with file.open("rb") as source:
        raw = source.read(MAX_MOCK_BYTES + 1)
    if len(raw) > MAX_MOCK_BYTES:
        raise ValueError("The saved test suite exceeds 1 MiB.")
    try:
        data: object = json.loads(raw)
    except RecursionError as error:
        raise ValueError("Too many nested fields in the saved suite.") from error
    if not isinstance(data, dict) or set(data) != {"tests"} or not isinstance(data["tests"], list):
        raise ValueError("Cannot read the saved test suite.")
    return StoredSuite(hashlib.sha256(raw).hexdigest(), data["tests"])


def suite_count(profile: Path, project: str, identity: str) -> int | None:
    file = suite_file(profile, project, identity)
    try:
        if not file.exists():
            return 0
        return len(read_suite(file).tests)
    except (OSError, ValueError):
        # An unreadable suite must not prevent opening its board or other skills.
        return None


@dataclass(frozen=True, slots=True)
class SaveSuiteRequest:
    file: Path
    version: object
    suite: TestSuite


class SaveSuiteUseCase:
    def Execute(self, request: SaveSuiteRequest) -> Result[str]:
        # Keep a saved suite readable as a standalone test file.
        contents = json.dumps(request.suite, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(contents) > MAX_MOCK_BYTES:
            return Failure("Keep the saved suite within 1 MiB. Shorten the sample values or export separate cases.")

        # Check the revision under the library's save lock before replacing local tests.
        try:
            with saving(request.file.parent.parent):
                return self._replace(request, contents)
        except (OSError, ValueError) as error:
            return Failure.from_error(error)

    def _replace(self, request: SaveSuiteRequest, contents: bytes) -> Result[str]:
        current = read_suite(request.file)
        if request.version != current.version:
            return Failure("Tests changed in another window. Export your edits and reopen the suite.")
        if not request.suite["tests"]:
            request.file.unlink(missing_ok=True)
            return Success("")
        replace_bytes(request.file, contents)
        return Success(hashlib.sha256(contents).hexdigest())
