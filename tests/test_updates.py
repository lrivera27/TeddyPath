"""Use only temporary files and local Git objects for update tests."""
import http.client
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from typing import Final
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from zipfile import ZipFile

from teddypath.editor import Editor
from teddypath.package import ENTRY, package, source_files
from teddypath.releases import PROJECT, REMOTE, TIP, build_revision, git
from teddypath.updates import Status, UpdateSession, _restart

ROOT: Final = Path(__file__).resolve().parents[1]


class OfflineUpdates(unittest.TestCase):
    def test_offline_session_never_starts_a_check(self) -> None:
        with TemporaryDirectory() as temp, patch("teddypath.updates.fetch") as fetch:
            editor = Editor(Path(temp))
            for method, path in (("GET", "/updates"), ("POST", "/updates/check"), ("POST", "/updates/install")):
                self.assertEqual(editor.request(method, path, {}), {"state": "offline"})
            fetch.assert_not_called()

    def test_replacement_announces_a_live_editor(self) -> None:
        with TemporaryDirectory() as temp, patch.dict(os.environ, LOCALAPPDATA=temp):
            entry = Path(temp) / "App with spaces.pyzw"
            entry.write_bytes(package(source_files(ROOT), ""))
            url = urlsplit(_restart(entry))
            self.assertEqual(url.hostname, "127.0.0.1")
            client = http.client.HTTPConnection(url.netloc, timeout=5)
            headers = {"Authorization": "Bearer " + url.fragment}
            try:
                client.request("GET", "/updates")
                self.assertEqual(client.getresponse().status, 401)
                client.request("GET", "/updates", headers=headers)
                info: Status = json.loads(client.getresponse().read())
                self.assertTrue(info["restart"])
                self.assertTrue(info["portable"])
                self.assertFalse(info["auto"])
            finally:
                client.request("POST", "/close", headers=headers)
                client.getresponse().read()
                client.close()


@unittest.skipUnless(shutil.which("git"), "Requires local Git")
class UpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Update test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.profile = self.root / "settings"
        self.profile.mkdir()
        self.work = self.root / "checkout"
        self.work.mkdir()
        git(self.work, "init", "-q", "-b", "main", "--template=")
        git(self.work, "remote", "add", "origin", REMOTE)
        for name, data in source_files(ROOT).items():
            file = self.work / name
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(data)
        self.base = self._revision("First")
        self.entry = self.root / "TeddyPath.pyzw"
        self.entry.write_bytes(package(source_files(self.work), self.base))
        self.newer = self._revision("A better editor")
        self.latest = self.newer
        local = patch("teddypath.updates.fetch", self._fetch)
        local.start()
        self.addCleanup(local.stop)

    def _revision(self, title: str) -> str:
        (self.work / "teddypath" / "version.js").write_text("// " + title, encoding="utf-8")
        git(self.work, "add", ".")
        git(self.work, "-c", "commit.gpgsign=false", "commit", "-qm", title)
        return git(self.work, "rev-parse", "HEAD")

    def _fetch(self, directory: Path) -> str:
        git(directory, "init", "--bare", "--quiet", "--template=")
        git(directory, "fetch", "--quiet", str(self.work), self.latest + ":" + TIP, protocol="file")
        return git(directory, "rev-parse", TIP)

    def _finish(self, session: UpdateSession, action: str, revision: str = "") -> Status:
        session.request("POST", "/updates/" + action, {"revision": revision})
        worker = session.worker
        assert worker is not None
        worker.join(15)
        self.assertFalse(worker.is_alive())
        return session.request("GET", "/updates", {})

    def test_portable_update_requires_review_and_preserves_preferences(self) -> None:
        session = UpdateSession(self.entry, self.profile, restart=False)
        session.request("POST", "/updates/auto", {"enabled": True})
        result = self._finish(session, "check")
        self.assertEqual(result["state"], "available", result)
        self.assertEqual(result["subject"], "A better editor")
        self.assertEqual(result["compare"], f"{PROJECT}/compare/{self.base}...{self.newer}")
        with self.assertRaises(ValueError):
            session.request("POST", "/updates/install", {"revision": self.base})
        installed = self._finish(session, "install", self.newer)
        self.assertEqual(installed["state"], "installed", installed)
        with ZipFile(self.entry) as app:
            self.assertEqual(app.read("teddypath/version.js"), b"// A better editor")
        updated = UpdateSession(self.entry, self.profile, restart=False)
        self.assertTrue(updated.auto)
        self.assertEqual(self._finish(updated, "check")["state"], "current")

    def test_reject_moved_tip_and_rollback_failed_restart(self) -> None:
        session = UpdateSession(self.entry, self.profile, restart=True)
        original = self.entry.read_bytes()
        self._finish(session, "check")
        self.latest = self.base
        self.assertIn("changed", self._finish(session, "install", self.newer)["message"])
        self.latest = self.newer
        self._finish(session, "check")
        with patch("teddypath.updates._restart", return_value=""):
            self.assertIn("restored", self._finish(session, "install", self.newer)["message"])
        self.assertEqual(self.entry.read_bytes(), original)

    def test_modified_archive_is_protected_even_with_version_stamp(self) -> None:
        session = UpdateSession(self.entry, self.profile, restart=False)
        self._finish(session, "check")
        self.entry.write_bytes(package(source_files(self.work), self.base))
        self.assertIn("changed", self._finish(session, "install", self.newer)["message"])
        changed = UpdateSession(self.entry, self.profile, restart=False)
        self.assertEqual(self._finish(changed, "check")["state"], "unrecognized")
        self.entry.write_bytes(package(source_files(self.work), ""))
        unstamped = UpdateSession(self.entry, self.profile, restart=False)
        self.assertEqual(self._finish(unstamped, "check")["state"], "current")

    def test_source_requires_clean_main_then_fast_forwards(self) -> None:
        git(self.work, "switch", "-qc", "development")
        other = UpdateSession(self.work / ENTRY, self.profile, restart=False)
        self.assertEqual(other.release.state, "local")
        git(self.work, "switch", "-q", "main")
        git(self.work, "reset", "--keep", self.base)
        session = UpdateSession(self.work / ENTRY, self.profile, restart=False)
        self.assertEqual(self._finish(session, "check")["state"], "available")
        notes = self.work / "teddypath/local.js"
        notes.write_text("keep", encoding="utf-8")
        self.assertEqual(build_revision(self.work), "")
        self.assertIn("local edits", self._finish(session, "install", self.newer)["message"])
        self.assertEqual(notes.read_text(encoding="utf-8"), "keep")
        notes.unlink()
        installed = self._finish(session, "install", self.newer)
        self.assertEqual(installed["state"], "installed", installed)
        self.assertEqual(build_revision(self.work), self.newer)

    def test_failed_check_can_be_retried(self) -> None:
        session = UpdateSession(self.entry, self.profile, restart=False)
        with patch("teddypath.updates.fetch", side_effect=subprocess.TimeoutExpired("git", 1)):
            self.assertIn("connection", self._finish(session, "check")["message"])
        self.assertEqual(self._finish(session, "check")["state"], "available")
