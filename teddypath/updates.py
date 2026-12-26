"""Per-window update checks and explicit installation of a reviewed main revision."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread, Timer
from time import time
from typing import Final, TypedDict
from zipfile import BadZipFile, ZipFile
import zlib

from .library import _write
from .package import ENTRY, MAX_APP_BYTES
from .releases import (NO_WINDOW, PROJECT, REVISION, UpdateError, advance, candidate,
                       fetch, git, identify, linked, source_revision)


STARTUP_SECONDS: Final = 15


@dataclass(frozen=True)
class Release:
    state: str
    current: str = ""
    latest: str = ""
    subject: str = ""
    message: str = ""
    reopen: str = ""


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


def _read_app(entry: Path) -> bytes:
    info = entry.lstat()
    if not stat.S_ISREG(info.st_mode) or linked(entry) or info.st_nlink != 1 or info.st_size > MAX_APP_BYTES:
        raise UpdateError("Use an ordinary local copy of TeddyPath.pyzw to update.")
    return entry.read_bytes()


def _replace(entry: Path, before: bytes, after: bytes) -> None:
    with TemporaryDirectory(dir=entry.parent, prefix=".teddypath-", ignore_cleanup_errors=True) as temp:
        staged = Path(temp) / entry.name
        staged.write_bytes(after)
        staged.chmod(stat.S_IMODE(entry.stat().st_mode))
        if _read_app(entry) != before:
            raise UpdateError("This app changed on disk. Reopen it before updating.")
        staged.replace(entry)


def _restart(entry: Path) -> str:
    """The replacement window server prints a local URL only after loading its editor."""
    process = subprocess.Popen([sys.executable, "-I", "-S", "-B", str(entry), "--resume-window"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               creationflags=NO_WINDOW)
    assert process.stdout is not None
    deadline = Timer(STARTUP_SECONDS, process.kill)
    deadline.start()
    try:
        address = process.stdout.readline(256).strip()
        if process.poll() is None and re.fullmatch(rb"http://127\.0\.0\.1:\d{1,5}/#[A-Za-z0-9_-]{43}", address):
            Thread(target=process.wait, daemon=True, name="Replacement server").start()
            return address.decode("ascii")
        process.kill()
        process.wait()
        return ""
    finally:
        deadline.cancel()
        process.stdout.close()


def _compare(directory: Path, current: str, latest: str) -> Release:
    if current == latest:
        return Release("current", current, latest)
    try:
        git(directory, "merge-base", "--is-ancestor", current, latest)
    except subprocess.CalledProcessError:
        return Release("different", current, latest)
    subject = git(directory, "log", "-1", "--no-notes", "--no-show-signature", "--format=%s", latest)
    return Release("available", current, latest, subject[:240])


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
        self.release = Release("idle")
        try:
            self.auto = self.preference.is_file() and self.preference.read_bytes().strip() == b"true"
            self.release = self._initial()
        except (OSError, ValueError, BadZipFile, subprocess.SubprocessError):
            self.release = Release("local")

    def _initial(self) -> Release:
        if not self.portable and self.entry.name != ENTRY:
            return Release("local")
        if not self.portable:
            version = source_revision(self.entry.parent)
            return Release("idle", version) if version else Release("local")
        self.archive = _read_app(self.entry)
        with ZipFile(BytesIO(self.archive)) as archive:
            version = archive.comment.decode("ascii")
        return Release("idle", version if REVISION.fullmatch(version) else "")

    def request(self, method: str, path: str, data: dict[str, object]) -> Status:
        with self.lock:
            if method == "GET" and path == "/updates":
                return self._status()
            if method != "POST" or self.action or self.release.state in ("installed", "local"):
                raise ValueError("Updates are unavailable or already in progress.")
            if path == "/updates/auto" and isinstance(data.get("enabled"), bool):
                _write(self.preference, data["enabled"])
                self.auto = data["enabled"] is True
                return self._status()
            if path not in ("/updates/check", "/updates/install"):
                raise ValueError("Unknown update action.")
            if path == "/updates/install" and (self.release.state != "available" or
                                               data.get("revision") != self.release.latest):
                raise ValueError("Check again and review the latest version before installing.")
            self.action = path.rsplit("/", 1)[1]
            self.failure = ""
            self.worker = Thread(target=self._run, args=(self.action, self.release), name="TeddyPath update",
                                 daemon=False)
            self.worker.start()
            return self._status()

    def _status(self) -> Status:
        item = self.release
        compare = f"{PROJECT}/compare/{item.current}...{item.latest}" if item.state == "available" else ""
        return {"state": item.state, "current": item.current, "latest": item.latest, "subject": item.subject,
                "message": self.failure or item.message, "reopen": item.reopen, "compare": compare,
                "auto": self.auto, "checked": self.checked, "action": self.action,
                "portable": self.portable, "restart": self.restart}

    def _run(self, action: str, previous: Release) -> None:
        result = previous
        failure = ""
        try:
            with TemporaryDirectory(prefix="teddypath-update-", ignore_cleanup_errors=True) as temp:
                result = self._update(Path(temp), action, previous)
        except UpdateError as error:
            failure = str(error)
        except (OSError, subprocess.SubprocessError):
            failure = "Could not complete the update. Check Git, your connection and folder permissions."
        except (ValueError, BadZipFile, KeyError, SyntaxError, EOFError, zlib.error):
            failure = "Could not verify the app files. Try a newer release."
        finally:
            with self.lock:
                self.release = result
                self.failure = failure
                self.checked = int(time())
                self.action = ""

    def _update(self, directory: Path, action: str, previous: Release) -> Release:
        if self.archive is not None and _read_app(self.entry) != self.archive:
            raise UpdateError("This copy changed on disk. Reopen TeddyPath before checking again.")
        latest = fetch(directory)
        if action == "install" and latest != previous.latest:
            raise UpdateError("Main changed since the last check. Check again to review the new version.")
        current = previous.current
        if self.archive is not None:
            current = identify(directory, self.archive, current)
        if not current:
            return Release("unrecognized")
        release = _compare(directory, current, latest)
        if action != "install" or release.state != "available":
            return release
        if current != previous.current:
            raise UpdateError("This build changed. Check again before updating.")
        return self._install(directory, release)

    def _install(self, directory: Path, release: Release) -> Release:
        app = candidate(directory, release.latest)
        if self.archive is None:
            advance(self.entry.parent, directory, release.current, release.latest)
        else:
            _replace(self.entry, self.archive, app)
        if not self.restart:
            return Release("installed", release.latest)
        try:
            address = _restart(self.entry)
        except (OSError, subprocess.SubprocessError):
            address = ""
        if not address and self.archive is not None:
            _replace(self.entry, app, self.archive)
            raise UpdateError("Could not restart. Your previous app was restored.")
        return Release("installed", release.latest, reopen=address)
