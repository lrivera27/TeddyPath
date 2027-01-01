from pathlib import Path
import tomllib

from teddypath.library import Library
from teddypath.skills.definition import ToolFields

from .fixture import COUNT, POSITIVE, SkillLibrary, folder_bytes


class ToolPreviewTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.tool: ToolFields = {"name": "count", "description": "Count the words in a file.",
                                 "arguments": ["document"], "script": COUNT}
        self.review: dict[str, object] = {"instruction": "Review a document.", "tools": [self.tool]}
        self.draft = self.library.change("create", {
            "name": "Notes", "steps": ["Start", self.review], "preview": True,
        })

    def test_reopened_preview_exposes_only_the_tools_of_the_visible_instruction(self) -> None:
        # Arrange
        first = self.library.change("start", self.draft)
        sut = Library(self.profile)

        # Act
        second = sut.change("complete", first)

        # Assert
        self.assertNotIn("tools", first)
        self.assertEqual(second["tools"], [self.tool])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_tool_is_a_bundled_file_with_a_matching_source_copy(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("save", self.draft)
        root = self.folder / "notes"

        # Act
        preview = sut.change("files", saved)

        # Assert
        contents = preview["contents"]
        assert isinstance(contents, dict)
        tools: list[dict[str, str]] = tomllib.loads(contents["skill.toml"])["steps"][1]["tools"]
        self.assertEqual(tools[0]["source"], COUNT)
        self.assertEqual(contents[tools[0]["execute"]], COUNT)
        self.assertEqual((root / tools[0]["execute"]).read_bytes(), COUNT.encode("utf-8"))

    def test_removing_a_tool_republishes_without_stale_files_and_preserves_history(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("save", self.draft)
        removed = sut.change("save", dict(saved, steps=["Start", "Review a document."]))
        root = self.folder / "notes"

        # Act
        restored = Library(self.profile).change("restore", dict(removed, version=1))

        # Assert
        self.assertEqual(restored["steps"], ["Start", self.review])
        self.assertNotIn("tools", (root / "skill.toml").read_text(encoding="utf-8"))
        self.assertFalse((root / "scripts/tool-2-count.py").exists())

    def test_tools_put_aside_on_a_script_card_stay_local_across_restarts(self) -> None:
        # Arrange
        inactive = [{}, {"text": "Review a document.", "tools": [self.tool]}]
        saved = self.library.change("save", dict(self.draft, steps=["Start", {"script": "print(1)"}],
                                                  alternates=inactive))
        sut = Library(self.profile)

        # Act
        reopened = sut.change("inspect", saved)

        # Assert
        self.assertEqual(reopened["alternates"], inactive)
        self.assertNotIn(COUNT.encode("utf-8"), folder_bytes(self.folder / "notes").values())
        self.assertNotIn("tools", (self.folder / "notes/skill.toml").read_text(encoding="utf-8"))


class LoopPreviewTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.settings: list[dict[str, object]] = [
            {"x": 22, "y": 0, "line": "hidden", "outgoing": "bottom"},
            {"x": 22, "y": 220, "incoming": "top"},
        ]
        self.saved = self.library.change("create", {
            "name": "Review", "steps": [{"instruction": "Read", "passes": 2}, "Report"],
            "snap": True, "lines": "straight", "layout": self.settings,
        })

    def test_reopened_board_retains_connector_and_grid_settings(self) -> None:
        # Arrange
        sut = Library(self.profile)

        # Act
        opened = sut.change("inspect", self.saved)

        # Assert
        self.assertEqual(opened["layout"], self.settings)
        self.assertTrue(opened["snap"])
        self.assertEqual(opened["lines"], "straight")

    def test_grid_and_line_settings_do_not_change_published_files(self) -> None:
        # Arrange
        sut = self.library
        before = sut.change("files", self.saved)
        moved = sut.change("layout", dict(self.saved, lines="hidden", snap=False))

        # Act
        after = sut.change("files", moved)

        # Assert
        self.assertEqual(after, before)

    def test_invalid_line_style_preserves_the_last_saved_layout(self) -> None:
        # Arrange
        sut = self.library
        moved = sut.change("layout", dict(self.saved, lines="hidden", snap=False))
        before = sut.file.read_bytes()

        # Act
        with self.assertRaises(ValueError):
            sut.change("layout", dict(moved, lines="bad"))

        # Assert
        self.assertEqual(sut.file.read_bytes(), before)

    def test_reopened_preview_visits_each_pass_in_order_before_finishing(self) -> None:
        # Arrange
        moved = self.library.change("layout", dict(self.saved, lines="hidden", snap=False))
        first = self.library.change("start", moved)
        second = Library(self.profile).change("complete", first)
        last = Library(self.profile).change("complete", second)
        sut = Library(self.profile)

        # Act
        done = sut.change("complete", last)

        # Assert
        self.assertEqual((first["card"], first["visit"]), (1, 1))
        self.assertEqual((second["card"], second["visit"]), (1, 2))
        self.assertEqual((last["card"], last["visit"]), (2, 1))
        self.assertEqual(done["mode"], "done")


class FilePreviewTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.layout = [{"x": 410, "y": -15}, {"x": -31, "y": 100}]
        self.draft = self.library.change("create", dict(self.data, preview=True, layout=self.layout))

    def test_preview_renders_ordered_scripts_and_verifier_sources_without_installing(self) -> None:
        # Arrange
        sut = self.library

        # Act
        result = sut.change("files", self.draft)

        # Assert
        self.assertEqual(list(self.folder.iterdir()), [])
        contents = result["contents"]
        assert isinstance(contents, dict)
        steps: list[dict[str, object]] = tomllib.loads(contents["skill.toml"])["steps"]
        self.assertEqual(steps[0]["source"], COUNT)
        self.assertEqual(steps[0]["check_source"], POSITIVE)
        self.assertEqual(len(steps), 2)
        self.assertEqual(steps[0]["execute"], "scripts/step-1.py")
        self.assertEqual(steps[1]["execute"], "scripts/step-2.py")

    def test_save_publishes_exactly_the_previewed_files(self) -> None:
        # Arrange
        sut = self.library
        preview = sut.change("files", self.draft)
        installed = self.folder / "count-words"

        # Act
        sut.change("save", self.draft)

        # Assert
        self.assertEqual(self._read_text_files(installed), preview["contents"])

    def _read_text_files(self, folder: Path) -> dict[str, str]:
        return {name: data.decode("utf-8") for name, data in folder_bytes(folder).items()}


class BoardRevisionTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        layout = [{"x": 410, "y": -15}, {"x": -31, "y": 100}]
        draft = self.library.change("create", dict(self.data, preview=True, layout=layout))
        self.preview = self.library.change("files", draft)
        self.saved = self.library.change("save", draft)
        self.moved = self.library.change("layout", dict(self.saved, layout=layout[::-1], steps=["Ignored"]))
        self.sut = Library(self.profile)

    def test_inspection_since_current_revision_returns_only_the_revision(self) -> None:
        # Arrange
        revision = self.moved["revision"]

        # Act
        latest = self.sut.change("inspect", dict(self.moved, since=revision))

        # Assert
        self.assertEqual(latest, {"revision": revision})

    def test_inspection_since_an_older_revision_returns_the_moved_board(self) -> None:
        # Arrange
        previous = dict(self.saved, since=self.saved["revision"])

        # Act
        latest = self.sut.change("inspect", previous)

        # Assert
        self.assertEqual(latest, self.moved)

    def test_moving_cards_persists_their_order_without_marking_the_skill_pending(self) -> None:
        # Arrange
        expected = [{"x": -31, "y": 100}, {"x": 410, "y": -15}]

        # Act
        opened = self.sut.change("inspect", self.moved)

        # Assert
        self.assertEqual(opened["layout"], expected)
        self.assertFalse(self.moved["pending"])

    def test_layout_updates_cannot_change_step_contents(self) -> None:
        # Arrange
        expected = self.preview

        # Act
        files = self.sut.change("files", self.moved)

        # Assert
        self.assertEqual(files, expected)

    def test_stale_layout_update_preserves_the_newer_board(self) -> None:
        # Arrange
        before = self.sut.file.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "changed"):
            self.sut.change("layout", self.saved)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)

    def test_invalid_positions_leave_the_saved_layout_intact(self) -> None:
        # Arrange
        before = self.sut.file.read_bytes()
        invalid: list[object] = [[], [{}, {}], [{"x": True, "y": 1}] * 2, [{"x": float("inf"), "y": 0}] * 2]

        # Act
        self._reject_positions(invalid)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)

    def _reject_positions(self, layouts: list[object]) -> None:
        for layout in layouts:
            with self.subTest(layout=layout), self.assertRaises(ValueError):
                self.sut.change("layout", dict(self.moved, layout=layout))
