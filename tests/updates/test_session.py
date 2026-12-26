import http.client
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from urllib.parse import urlsplit
import unittest
from unittest.mock import patch

from teddypath.contracts import Failure
from teddypath.editor import Editor
from teddypath.package import package, source_files
from teddypath.updates import Status, UpdateSession
from teddypath.updates.check.fetch_main import FetchMainRequest, FetchMainUseCase
from teddypath.updates.install.restart import restart

from .fixture import ROOT


class UpdateSessionTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Offline session ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_offline_session_never_starts_a_check(self) -> None:
        # Arrange
        sut = Editor(self.root)

        # Act
        with patch.object(FetchMainUseCase, "_fetch") as fetch:
            result = sut.request("POST", "/updates/check", {})

        # Assert
        self.assertEqual(result, {"state": "offline"})
        fetch.assert_not_called()

    def test_offline_session_rejects_installation(self) -> None:
        # Arrange
        sut = Editor(self.root)

        # Act
        result = sut.request("POST", "/updates/install", {})

        # Assert
        self.assertEqual(result, {"state": "offline"})

    def test_offline_session_reports_disabled_state(self) -> None:
        # Arrange
        sut = Editor(self.root)

        # Act
        result = sut.request("GET", "/updates", {})

        # Assert
        self.assertEqual(result, {"state": "offline"})

    def test_fetch_refuses_a_redirect_before_contacting_the_remote(self) -> None:
        # Arrange
        sut = FetchMainUseCase()
        request = FetchMainRequest(self.root, None)

        # Act
        with patch("teddypath.updates.check.fetch_main.git", side_effect=["", "https://other.invalid"]):
            result = sut.Execute(request)

        # Assert
        self.assertEqual(result, Failure("Git redirected the update repository. Check your Git settings."))

    def test_unavailable_worker_does_not_block_retry(self) -> None:
        # Arrange
        path = self.root / "App.pyzw"
        path.write_bytes(package(source_files(ROOT), ""))
        sut = UpdateSession(path, self.root, restart=False)

        # Act
        with patch("teddypath.updates.session.Thread.start", side_effect=RuntimeError("cannot start")):
            with self.assertRaisesRegex(ValueError, "retry"):
                sut.request("POST", "/updates/check", {})

        # Assert
        self.assertEqual(sut.request("GET", "/updates", {})["action"], "")

    def test_busy_session_rejects_a_second_request(self) -> None:
        # Arrange
        path = self.root / "App.pyzw"
        path.write_bytes(package(source_files(ROOT), ""))
        sut = UpdateSession(path, self.root, restart=False)
        resume = Event()

        def hold_fetch(directory: Path) -> str:
            resume.wait(5)
            return ""

        local = patch.object(FetchMainUseCase, "_fetch", side_effect=hold_fetch)
        local.start()
        self.addCleanup(local.stop)
        sut.request("POST", "/updates/check", {})
        worker = sut.worker
        assert worker is not None
        self.addCleanup(worker.join, 5)
        self.addCleanup(resume.set)

        # Act
        with self.assertRaisesRegex(ValueError, "in progress"):
            sut.request("POST", "/updates/check", {})

        # Assert
        self.assertIs(sut.worker, worker)
        self.assertEqual(sut.request("GET", "/updates", {})["action"], "check")

    def test_replacement_announces_an_authenticated_local_editor(self) -> None:
        # Arrange
        sut = self.root / "App with spaces.pyzw"
        sut.write_bytes(package(source_files(ROOT), ""))

        # Act
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root), PATH=""):
            address = restart(sut)

        # Assert
        assert address is not None
        url = urlsplit(address)
        self.assertEqual(url.hostname, "127.0.0.1")
        client = http.client.HTTPConnection(url.netloc, timeout=5)
        headers = {"Authorization": "Bearer " + url.fragment}
        self.addCleanup(self._close, client, headers)
        client.request("GET", "/updates")
        self.assertEqual(client.getresponse().status, 401)
        client.request("GET", "/updates", headers=headers)
        info: Status = json.loads(client.getresponse().read())
        self.assertTrue(info["restart"])
        self.assertTrue(info["portable"])
        self.assertFalse(info["auto"])

    def _close(self, client: http.client.HTTPConnection, headers: dict[str, str]) -> None:
        try:
            client.request("POST", "/close", headers=headers)
            client.getresponse().read()
        finally:
            client.close()
