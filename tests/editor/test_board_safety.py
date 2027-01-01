"""Run the editor's own JavaScript in an installed browser with a disposable offline profile."""
from html import unescape
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import unittest

from teddypath.editor import Editor
from teddypath.editor.browser import _browsers


class BoardSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        browser = next(_browsers(), None)
        if browser is None:
            self.skipTest("Requires an installed Edge or Chrome browser.")

        self.browser = browser
        temp = TemporaryDirectory(prefix="TeddyPath editor ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.page = self.base / "editor.html"
        fixture = Path(__file__).with_name("board_safety.js").read_bytes()
        editor = Editor(self.base / "profile")
        self.page.write_bytes(editor.html().replace(b"</head>", b"<script>" + fixture + b"</script></head>"))

    def test_switching_to_a_brief_saves_the_inactive_code_separately(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("draft")

        # Assert
        self.assertEqual(result["active"], {"brief": "New brief"})
        self.assertEqual(result["brief"], "New brief")
        self.assertEqual(result["script"], "print('new code')\n")

    def test_imported_tool_can_be_edited_and_moves_with_its_instruction(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("toolEdit")

        # Assert
        self.assertEqual(result["code"], "print('sample')")
        self.assertEqual(result["badge"], "1")
        self.assertEqual(result["signature"], "sys.argv[1] = project   ·   sys.argv[2] = build_id")
        self.assertEqual(result["tool"], {"name": "build_details", "description": "Look up a build.",
                                         "inputs": ["project"], "arguments": ["build_id"], "script": "print(42)"})

    def test_changing_step_type_retains_inactive_tools_in_the_local_draft(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("toolDraft")

        # Assert
        self.assertEqual(result, {"hidden": True, "active": {"brief": "", "inputs": ["project"]},
                                  "restored": "build_details"})

    def test_copying_a_tool_allows_independent_code_and_inputs(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("toolCopy")

        # Assert
        self.assertTrue(result["missing"])
        self.assertEqual(result["original"], "print('sample')")
        self.assertEqual(result["copy"], {"name": "build_details", "description": "Look up a build.",
                                         "arguments": ["build_id"], "script": "print('second')"})

    def test_deleting_the_last_tool_restores_the_ordinary_instruction(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("toolRemove")

        # Assert
        self.assertEqual(result, {"step": {"instruction": "Inspect builds.", "inputs": ["project"]}, "count": 0})

    def test_in_flight_import_blocks_edits_until_the_new_script_is_visible(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("success")

        # Assert
        self.assertEqual(result, {"blocked": True, "editable": True, "source": "print(42)"})

    def test_failed_import_releases_the_original_brief_for_editing(self) -> None:
        # Arrange
        sut = self._render

        # Act
        result = sut("fail")

        # Assert
        self.assertEqual(result, {"blocked": True, "editable": True, "source": "Print receipt"})

    def _render(self, scenario: str) -> dict[str, object]:
        command = [
            str(self.browser), "--headless", "--dump-dom", "--no-first-run", "--disable-extensions",
            "--disable-background-networking", "--disable-component-update", "--no-default-browser-check",
            "--disable-sync", "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND",
            # Let the browser finish reading the selected Python file after the page loads.
            "--virtual-time-budget=30000", f"--user-data-dir={self.base / 'browser'}", f"{self.page.as_uri()}?{scenario}",
        ]
        page = subprocess.run(command, cwd=self.base, capture_output=True, check=True, timeout=25)
        title = re.search(r"<title>(.*?)</title>", page.stdout.decode("utf-8"))
        if title is None:
            self.fail("The browser did not return an editor page.")
        self.assertTrue(title.group(1).startswith("{"), f"Editor check did not finish. {title.group(1)}")
        result: dict[str, object] = json.loads(unescape(title.group(1)))
        return result
