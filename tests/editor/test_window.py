import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from teddypath.editor import Editor
from teddypath.editor.window import Window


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
