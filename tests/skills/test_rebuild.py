"""Rebuild from the portable TOML without access to the original draft or generated Python."""
import json
from pathlib import Path
import shutil
import tomllib
from typing import cast

from teddypath.editor import Editor
from teddypath.library import Library
from teddypath.library.shared.history import Draft

from .fixture import StandaloneSkill, folder_bytes, label_steps, label_suite
from .test_sections import _review


class RebuildTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.editor = Editor(self.profile)
        self.addCleanup(self.editor.close)

    def _rebuild(self, text: str) -> Draft:
        return cast(Draft, self.editor.request("POST", "/rebuild", {"toml": text}))

    def _plan(self, data: dict[str, object]) -> str:
        saved = self.library.change("create", data)
        file = Path(str(saved["destination"])) / "skill.toml"
        return file.read_text(encoding="utf-8")

    def test_section_tools_round_trip_names_bindings_and_sources(self) -> None:
        # Arrange
        tool = {"name": "status", "description": "Look up a build.", "inputs": ["repo"],
                "arguments": ["build_id"], "script": "import sys\nprint(sys.argv[2])\n"}
        steps = [{"section": {"name": "Inspect", "count": 1}, "instruction": "Inspect the build.",
                  "inputs": ["repo"], "tools": [tool]}]
        text = self._plan({"name": "Builds", "steps": steps})
        sut = self._rebuild

        # Act
        board = sut(text)

        # Assert
        self.assertEqual(board["steps"], steps)

    def test_rebuild_rejects_a_tool_script_pointing_to_an_unrelated_file(self) -> None:
        # Arrange
        tool = {"name": "find", "description": "Search.", "script": "print(1)"}
        text = self._plan({"name": "Builds", "steps": [{"instruction": "Read.", "tools": [tool]}]})
        tampered = text.replace("scripts/tool-1-find.py", "scripts/run.py")
        before = folder_bytes(self.folder)
        sut = self._rebuild

        # Act
        with self.assertRaises(ValueError):
            sut(tampered)

        # Assert
        self.assertEqual(folder_bytes(self.folder), before)

    def test_rebuild_preserves_section_membership_positions_and_branch_targets_after_reopen(self) -> None:
        # Arrange
        layout: list[dict[str, object]] = [{"x": i * 300, "y": -21} for i in range(6)]
        layout[1].update(section={"x": 380, "y": 185}, outgoing="bottom")
        layout[3].update(section={"x": 720, "y": -219})
        original = dict(_review(), layout=layout, snap=True, lines="straight", model_invocable=False)
        text = self._plan(original)
        before = folder_bytes(self.folder)
        shutil.rmtree(self.profile)
        shutil.rmtree(self.folder)
        self.folder.mkdir()
        fresh = Library(self.profile)
        fresh.configure(self.location)
        sut = self._rebuild

        # Act
        board = sut(text)
        saved = fresh.change("create", dict(board))
        opened = Library(self.profile).change("inspect", saved)

        # Assert
        self.assertEqual(opened["steps"], original["steps"])
        self.assertEqual(opened["layout"], layout)
        self.assertTrue(opened["snap"])
        self.assertEqual(opened["lines"], "straight")
        self.assertFalse(opened["model_invocable"])
        self.assertEqual(folder_bytes(self.folder), before)

    def test_rebuild_does_not_copy_private_tests_or_inactive_sources(self) -> None:
        # Arrange
        saved = self.library.change("create", {"name": "Label", "steps": label_steps(True),
                                              "alternates": [{"brief": "Private note"}]})
        self.editor.request("POST", "/mock/store", dict(saved, mock=json.dumps(label_suite()), version=""))
        before = folder_bytes(self.profile)
        text = (self.folder / "label/skill.toml").read_text(encoding="utf-8")
        sut = self._rebuild

        # Act
        board = sut(text)

        # Assert
        self.assertNotIn("Private", text)
        self.assertNotIn("alternates", board)
        self.assertNotIn("id", board)
        self.assertEqual(folder_bytes(self.profile), before)

    def test_instruction_task_and_brief_round_trip_without_accumulating_generated_headings(self) -> None:
        # Arrange
        steps = [
            {"section": {"name": "Review", "count": 2, "instruction": "First line.\nSecond line."},
             "python": "Read.\n\nThen count."},
            {"brief": "Name the report."},
            {"instruction": "Finish.", "id": "finish", "loop_from": 2, "passes": 2},
        ]
        text = self._plan({"name": "Read", "steps": steps})
        sut = self._rebuild

        # Act
        board = sut(text)

        # Assert
        self.assertEqual(board["steps"], steps)

    def test_incomplete_legacy_plan_refuses_to_silently_flatten_section_scripts(self) -> None:
        # Arrange
        text = self._plan({"name": "Review", "steps": label_steps(True)})
        legacy = text.split("[board]")[0] + "[[steps]]" + text.split("[[steps]]", 1)[1]
        plan = "\n".join(line for line in legacy.splitlines() if not line.startswith("section."))
        before = folder_bytes(self.folder)
        sut = self._rebuild

        # Act
        with self.assertRaisesRegex(ValueError, "History"):
            sut(plan)

        # Assert
        self.assertEqual(folder_bytes(self.folder), before)

    def test_flat_plan_remains_free_of_visual_fields(self) -> None:
        # Arrange
        text = self._plan({"name": "Labels", "steps": label_steps(False)})
        sut = self._rebuild

        # Act
        board = sut(text)

        # Assert
        self.assertEqual(board["steps"], label_steps(False))
        self.assertNotIn("board", tomllib.loads(text))
