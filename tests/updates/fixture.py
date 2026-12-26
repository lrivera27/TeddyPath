from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from typing import Final
import unittest
from unittest.mock import patch

from teddypath.package import ENTRY, package, source_files
from teddypath.updates import Status, UpdateSession
from teddypath.updates.check.fetch_main import FetchMainUseCase
from teddypath.updates.git import REMOTE, TIP, git


ROOT: Final = Path(__file__).resolve().parents[2]
WORKER_TIMEOUT_SECONDS: Final = 15


@unittest.skipUnless(shutil.which("git"), "Requires local Git")
class LocalReleases(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Update test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.profile = self.root / "settings"
        self.profile.mkdir()
        self.work = self.root / "checkout"
        self.work.mkdir()
        self._create_history()
        self.base = self._revision("First")
        self.entry = self.root / "TeddyPath.pyzw"
        self.entry.write_bytes(package(source_files(self.work), self.base))
        self.latest = self._revision("A better editor")
        local = patch.object(FetchMainUseCase, "_fetch", self._fetch)
        local.start()
        self.addCleanup(local.stop)

    def _create_history(self) -> None:
        git(self.work, "init", "-q", "-b", "main", "--template=")
        git(self.work, "remote", "add", "origin", REMOTE)
        self._identity("user.name", "Local Fixture")
        self._identity("user.email", "fixture@example.invalid")

        for name, data in source_files(ROOT).items():
            file = self.work / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)

    def _identity(self, key: str, fallback: str) -> None:
        try:
            git(self.work, "config", "--get", key)
        except subprocess.CalledProcessError:
            git(self.work, "config", "--local", key, fallback)

    def _revision(self, title: str) -> str:
        with (self.work / "teddypath" / "app.js").open("a", encoding="utf-8", newline="\n") as asset:
            asset.write("\n// " + title + "\n")

        git(self.work, "add", ".")
        git(self.work, "-c", "commit.gpgsign=false", "commit", "-qm", title)

        return git(self.work, "rev-parse", "HEAD")

    def _fetch(self, directory: Path) -> str:
        git(directory, "init", "--bare", "--quiet", "--template=")
        git(directory, "fetch", "--quiet", str(self.work), self.latest + ":" + TIP, protocol="file")

        return git(directory, "rev-parse", TIP)

    def _checkout(self) -> UpdateSession:
        git(self.work, "reset", "--keep", self.base)

        return UpdateSession(self.work / ENTRY, self.profile, restart=False)

    def _finish(self, session: UpdateSession, action: str, revision: str = "") -> Status:
        session.request("POST", "/updates/" + action, {"revision": revision})
        worker = session.worker
        assert worker is not None
        worker.join(WORKER_TIMEOUT_SECONDS)
        self.assertFalse(worker.is_alive())

        return session.request("GET", "/updates", {})
