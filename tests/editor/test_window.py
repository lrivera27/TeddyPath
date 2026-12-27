import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from teddypath.editor import Editor
from teddypath.editor.window import Window
from teddypath.runner import MAX_MOCK_BYTES


class WindowTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.editor = Editor(self.root / "profile")
        self.sut = Window(self.editor)
        self.addCleanup(self.sut.server_close)
        thread = Thread(target=self.sut.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.sut.shutdown)
        self.client = http.client.HTTPConnection(self.sut.host, timeout=5)
        self.addCleanup(self.client.close)
        self.auth = {"Authorization": "Bearer " + self.sut.token}

    def test_settings_require_session_token(self) -> None:
        # Arrange
        client = self.client

        # Act
        client.request("GET", "/location")

        # Assert
        self.assertEqual(client.getresponse().status, 401)

    def test_foreign_origin_is_denied_even_with_a_valid_token(self) -> None:
        # Arrange
        headers = dict(self.auth, Origin="https://example.org")

        # Act
        self.client.request("GET", "/location", headers=headers)

        # Assert
        self.assertEqual(self.client.getresponse().status, 403)

    def test_large_escaped_suite_fits_alongside_its_board(self) -> None:
        # Arrange
        case = {"inputs": {}, "steps": {"1": [{"stdout": "\\" * 500_000}]}}
        suite = json.dumps({"tests": [{"name": "Paths", "case": case}]})
        data = json.dumps({"name": "Paths", "steps": [{"script": "print('ok')"}], "mock": suite})
        sut = self.client

        # Act
        sut.request("POST", "/mock/load", data, self.auth)

        # Assert
        response = sut.getresponse()
        self.assertLess(len(suite), MAX_MOCK_BYTES)
        self.assertGreater(len(data), MAX_MOCK_BYTES)
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(response.read()), json.loads(suite))

    def test_large_test_envelope_does_not_allow_an_oversized_case(self) -> None:
        # Arrange
        data = json.dumps({"name": "Example", "steps": ["Review"], "mock": " " * (MAX_MOCK_BYTES + 1)})
        sut = self.client

        # Act
        sut.request("POST", "/mock/load", data, self.auth)

        # Assert
        response = sut.getresponse()
        self.assertEqual(response.status, 400)
        self.assertIn(b"1 MiB", response.read())

    def test_authorized_session_can_publish_to_selected_folder(self) -> None:
        # Arrange
        data = json.dumps({"name": "Review", "steps": ["Read", {"python": "Count rows"}, "Report"]})
        settings = json.dumps({"project": "folder:" + str(self.root)})
        self.client.request("POST", "/location", settings, self.auth)
        response = self.client.getresponse()
        response.read()

        # Act
        self.client.request("POST", "/skill/create", data, self.auth)

        # Assert
        self.assertEqual(response.status, 200)
        self.assertEqual(self.client.getresponse().status, 200)
        self.assertTrue((self.root / "review/skill.toml").is_file())

    def test_unexpected_failure_is_logged_without_exposing_the_error_to_the_browser(self) -> None:
        # Arrange
        failure = RuntimeError("private library details")

        # Act
        with patch.object(self.editor, "request", side_effect=failure), self.assertLogs(level="ERROR") as logs:
            self.client.request("GET", "/location", headers=self.auth)
            response = self.client.getresponse()

        # Assert
        self.assertEqual(response.status, 500)
        self.assertEqual(json.loads(response.read()), {"error": "Could not complete the editor request."})
        self.assertIn("private library details", logs.output[0])

    def test_startup_failure_is_also_a_safe_response(self) -> None:
        # Arrange
        failure = OSError("private file path")

        # Act
        with patch.object(self.editor, "html", side_effect=failure), self.assertLogs(level="ERROR"):
            self.client.request("GET", "/")
            response = self.client.getresponse()

        # Assert
        self.assertEqual(response.status, 500)
        self.assertNotIn(b"private file path", response.read())
