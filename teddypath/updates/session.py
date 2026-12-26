"""One window's update status, preferences and explicitly requested background work."""
from io import BytesIO
import logging
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from time import time
from typing import TypedDict
from zipfile import BadZipFile, ZipFile

from ..contracts import Failure, Result, Success
from ..package import ENTRY
from ..shared.files import write_json
from .archive import read_app
from .check.compare_release import CompareReleaseUseCase, Release
from .check.fetch_main import FetchMainRequest, FetchMainUseCase
from .check_update_orchestrator import CheckUpdateOrchestrator, CheckUpdateRequest
from .checkout import source_revision
from .git import GIT_FAILURE, PROJECT, REVISION, UpdateError
from .install.advance_checkout import AdvanceCheckoutUseCase
from .install.prepare_release import PrepareReleaseRequest, PrepareReleaseUseCase
from .install.replace_portable import ReplacePortableUseCase
from .install_update_orchestrator import InstallUpdateOrchestrator, InstallUpdateRequest


class Status(TypedDict):
    state: str
    current: str
    latest: str
    subject: str
    message: str
    reopen: str
    compare: str
    auto: bool
    checked: int
    action: str
    portable: bool
    restart: bool


class UpdateSession:
    def __init__(self, entry: Path, profile: Path, *, restart: bool) -> None:
        self.entry = entry.absolute()
        self.preference = profile / "updates.json"
        self.restart = restart
        self.portable = self.entry.suffix.lower() in (".pyz", ".pyzw")
        self.lock = Lock()
        self.worker: Thread | None = None
        self.action = ""
        self.checked = 0
        self.failure = ""
        self.archive: bytes | None = None
        self.auto = False
        self.check_update_orchestrator = CheckUpdateOrchestrator(FetchMainUseCase(), CompareReleaseUseCase())
        self.install_update_orchestrator = InstallUpdateOrchestrator(
            PrepareReleaseUseCase(), AdvanceCheckoutUseCase(), ReplacePortableUseCase(),
        )
        self.release = self._initial()

    def request(self, method: str, path: str, data: dict[str, object]) -> Status:
        with self.lock:
            if method == "GET" and path == "/updates":
                return self._status()

            if method != "POST" or self.action or self.release.state in ("installed", "local"):
                raise ValueError("Updates are unavailable or already in progress.")

            if path == "/updates/auto" and isinstance(data.get("enabled"), bool):
                write_json(self.preference, data["enabled"])
                self.auto = data["enabled"] is True
                return self._status()

            if path not in ("/updates/check", "/updates/install"):
                raise ValueError("Unknown update action.")

            install = path == "/updates/install"
            reviewed = self.release.state == "available" and data.get("revision") == self.release.latest

            if install and not reviewed:
                raise ValueError("Check again and review the latest version before installing.")

            self._start(install)
            return self._status()

    def _initial(self) -> Release:
        try:
            self.auto = self.preference.is_file() and self.preference.read_bytes().strip() == b"true"

            if self.portable:
                self.archive = read_app(self.entry)
                with ZipFile(BytesIO(self.archive)) as archive:
                    version = archive.comment.decode("ascii")
                return Release("idle", version if REVISION.fullmatch(version) else "")

            if self.entry.name != ENTRY:
                return Release("local")

            version = source_revision(self.entry.parent)
            return Release("idle", version) if version else Release("local")
        except (OSError, ValueError, BadZipFile, subprocess.SubprocessError):
            return Release("local")

    def _status(self) -> Status:
        item = self.release
        compare = f"{PROJECT}/compare/{item.current}...{item.latest}" if item.state == "available" else ""

        return {"state": item.state, "current": item.current, "latest": item.latest, "subject": item.subject,
                "message": self.failure, "reopen": item.reopen, "compare": compare,
                "auto": self.auto, "checked": self.checked, "action": self.action,
                "portable": self.portable, "restart": self.restart}

    def _start(self, install: bool) -> None:
        self.action = "install" if install else "check"
        self.failure = ""
        self.worker = Thread(target=self._run, args=(install, self.release), name="TeddyPath update", daemon=False)

        try:
            self.worker.start()
        except RuntimeError as error:
            self.action = ""
            self.worker = None
            raise ValueError("Could not start the update. Please retry.") from error

    def _run(self, install: bool, previous: Release) -> None:
        try:
            with TemporaryDirectory(prefix="teddypath-update-", ignore_cleanup_errors=True) as temp:
                result = self._update(Path(temp), install, previous)
        except UpdateError as error:
            result = Failure(str(error))
        except OSError:
            result = Failure(GIT_FAILURE)
        except Exception:
            logging.getLogger(__name__).exception("Unexpected update failure")
            result = Failure("Could not complete the update. Please retry.")

        with self.lock:
            self.checked = int(time())
            self.action = ""

            if isinstance(result, Failure):
                self.failure = result.reason
                return

            self.release = result.value

    def _update(self, directory: Path, install: bool, previous: Release) -> Result[Release]:
        if self.archive is not None and read_app(self.entry) != self.archive:
            return Failure("This copy changed on disk. Reopen TeddyPath before checking again.")

        fetch = FetchMainRequest(directory, previous.latest if install else None)
        check = CheckUpdateRequest(fetch, previous.current, self.archive)

        # Recheck every installation against a fresh copy of main
        checked = self.check_update_orchestrator.Orchestrate(check)

        if isinstance(checked, Failure):
            return checked

        if not install or checked.value.state != "available":
            return checked

        release = PrepareReleaseRequest(directory, checked.value.current, previous.current, checked.value.latest)
        update = InstallUpdateRequest(release, self.entry, self.archive, self.restart)

        # Publish only the reviewed release and obtain the replacement window address
        installed = self.install_update_orchestrator.Orchestrate(update)

        if isinstance(installed, Failure):
            return installed

        return Success(Release("installed", checked.value.latest, reopen=installed.value or ""))
