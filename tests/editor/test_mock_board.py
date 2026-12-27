"""Test browser controls against the real editor server with offline, temporary profiles."""
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from teddypath.editor import Editor
from teddypath.editor.browser import _browsers
from teddypath.editor.window import Window


class _MockBoard(Editor):
    def __init__(self, base: Path, scenario: str) -> None:
        super().__init__(base / "profile")
        self.library.configure("folder:" + str(base))
        fixture = Path(__file__).with_name("mock_board.js").read_bytes()
        self.fixture = fixture.replace(b"{{scenario}}", scenario.encode("ascii"))

    def html(self) -> bytes:
        return super().html().replace(b"</head>", b"<script>" + self.fixture + b"</script></head>")


class MockBoardTests(unittest.TestCase):
    def setUp(self) -> None:
        browser = next(_browsers(), None)
        if browser is None:
            self.skipTest("Requires an installed Edge or Chrome browser.")
        self.browser = browser
        temp = TemporaryDirectory(prefix="Offline mock board ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def _render(self, scenario: str, *, saved: bool = False) -> object:
        editor = _MockBoard(self.base, scenario)
        with Window(editor) as window:
            server = Thread(target=window.serve_forever, kwargs={"poll_interval": 0.05})
            server.start()
            try:
                title = self._open(window.url)
            finally:
                window.shutdown()
                server.join()
        editor.close()
        self.assertEqual(editor.library.file.exists(), saved, title)
        self.assertFalse((self.base / "review-an-order").exists())
        self.assertTrue(title.startswith("["), title)
        result: object = json.loads(title)
        return result

    def _open(self, url: str) -> str:
        command = [
            str(self.browser), "--headless", "--dump-dom", "--no-first-run", "--disable-extensions",
            "--disable-background-networking", "--disable-component-update", "--no-default-browser-check",
            "--disable-sync", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
            "--virtual-time-budget=30000", f"--user-data-dir={self.base / 'browser'}", url,
        ]
        page = subprocess.run(command, cwd=self.base, capture_output=True, check=True, timeout=25)
        title = re.search(r"<title>(.*?)</title>", page.stdout.decode("utf-8"))
        if title is None:
            self.fail("No editor title returned.")
        return unescape(title.group(1))

    def test_reopening_the_mock_keeps_samples_and_the_unsaved_board_separate(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("reopen")

        # Assert
        self.assertEqual(result, ["Test complete", '{"total":"42"}', "42\n", True, True])

    def test_one_mocked_dependency_feeds_a_real_check_and_real_router(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("hybrid", saved=True)

        # Assert
        self.assertEqual(result, ["Test complete", ["Real check", "Real script", "Simulated"],
                                  '{"total":"42"}', True, None])

    def test_declining_the_review_neither_saves_nor_starts_a_test(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("decline")

        # Assert
        self.assertEqual(result, [True, True, True, "Ready to test", True, False])

    def test_reopened_suite_shows_both_results_and_selects_the_failure(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("suite", saved=True)

        # Assert
        self.assertEqual(result, [["Accept order", "Missing order"], "1 passed · 1 failed",
                                  ["Missing order", "Blocked at Read order"], "Test complete", 3])

    def test_a_real_result_can_be_replayed_as_a_mock_without_a_second_approval(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("capture", saved=True)

        # Assert
        self.assertEqual(result, ["Matches expected result", "review\n", "Simulated", "review" + os.linesep])

    def test_new_duplicate_rename_and_delete_survive_an_editor_reload(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("manage", saved=True)

        # Assert
        self.assertEqual(result, [["First", "Third"], "42\n", "Sample total\n", "Saved locally"])

    def test_a_failed_check_can_be_retried_with_a_second_response(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("retry")

        # Assert
        self.assertEqual(result, ["Blocked at Read order", "Test complete", 4, "Retried", '{"total":"corrected"}'])

    def test_a_changed_route_fails_the_saved_expectation(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("compare")

        # Assert
        self.assertEqual(result, ["Matches expected result", "Result differs from expected", 2, '"skip\\n"'])

    def test_first_changed_check_input_opens_with_expected_and_actual_values(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("mismatch")

        # Assert
        self.assertEqual(result, ["Result differs from expected", True, "Mismatch", ["42", "43"]])

    def test_switching_to_a_script_error_and_back_preserves_custom_output(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("failure")

        # Assert
        self.assertEqual(result, ["Cannot read order", "42\n", "print('unsaved')"])

    def test_imported_stdout_keeps_its_line_endings_and_feeds_trimmed_text_to_the_check(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("output")

        # Assert
        self.assertEqual(result, ["Café 🍐\r\n", "Café 🍐"])

    def test_opening_a_file_validates_before_replacing_values_and_displays_only_text(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("load")

        # Assert
        self.assertEqual(result, ["Expected mock inputs: order.", "42\n", "<img src=x>", "Test complete", 0])

    def test_download_contains_only_sample_data_and_the_chosen_expectation(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("save")

        # Assert
        self.assertEqual(result, ["review-an-order.mock.json", {
            "inputs": {"order": "A-104"},
            "steps": {"read": [{"stdout": "42\n", "check": True}], "2": [{"stdout": "review\n"}],
                      "review": [{"answer": ""}]},
            "expect": {"path": ["read", "2", "review"], "stdout": None, "blocked": None,
                       "calls": [{"inputs": [["order", "A-104"]], "stdin": "42"},
                                 {"inputs": [["total", "42"]]}, {"inputs": [["total", "42"]]}]},
        }])
