import shutil
from typing import cast

from teddypath.library import Library

from .fixture import LocalLibrary


class SessionTests(LocalLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self.library
        self.sut.configure(self.location)

    def test_library_previews_only_the_first_three_step_types(self) -> None:
        # Arrange
        steps = ["Read notes", {"python": "Count rows"}, {"script": "print(42)"}, "Report"]
        self.sut.change("create", dict(self.data, steps=steps))

        # Act
        result = self.sut.browse(self.location)

        # Assert
        items = cast(list[dict[str, object]], result["items"])
        self.assertEqual(items[0]["kinds"], ["instruction", "python", "script"])
        self.assertEqual(items[0]["count"], 4)
        self.assertNotIn("steps", items[0])

    def test_preview_skips_install_and_shows_only_the_current_step(self) -> None:
        # Arrange
        draft = self.sut.change("create", dict(self.data, preview=True))

        # Act
        first = self.sut.change("start", draft)

        # Assert
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(first["instruction"], "Read")
        self.assertNotIn("steps", first)

    def test_preview_persists_its_position_and_rejects_a_stale_retry(self) -> None:
        # Arrange
        draft = self.sut.change("create", dict(self.data, preview=True))
        first = self.sut.change("start", draft)
        second = self.sut.change("complete", first)

        # Act
        with self.assertRaises(ValueError):
            self.sut.change("complete", first)

        # Assert
        self.assertIn("Count rows", str(second["instruction"]))
        self.assertEqual(Library(self.profile).change("inspect", draft), second)

    def test_return_to_editor_reveals_the_original_board(self) -> None:
        # Arrange
        draft = self.sut.change("create", dict(self.data, preview=True))
        first = self.sut.change("start", draft)
        second = self.sut.change("complete", first)
        third = self.sut.change("complete", second)
        done = self.sut.change("complete", third)

        # Act
        board = self.sut.change("edit", done)

        # Assert
        self.assertEqual(done["mode"], "done")
        self.assertEqual(board["steps"], self.data["steps"])

    def test_discovery_recognizes_only_complete_skills(self) -> None:
        # Arrange
        self.sut.change("create", self.data)
        path = self.root / "review"
        shutil.copytree(path, self.root / "copy")
        self._foreign_skill()

        # Act
        result = self.sut.browse(self.location)

        # Assert
        entry = (path / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("café", entry)
        self.assertNotIn("Count rows", entry)
        self.assertEqual(result["external"], ["copy"])
        with self.assertRaises(ValueError):
            self.sut.browse(self.location, "foreign")

    def test_open_library_recognizes_a_new_editable_skill_from_another_session(self) -> None:
        # Arrange
        self.sut.browse(self.location)
        created = Library(self.profile).change("create", self.data)

        # Act
        listing = self.sut.browse(self.location)

        # Assert
        items = cast(list[dict[str, object]], listing["items"])
        self.assertEqual(listing["external"], [])
        self.assertEqual(items[0]["id"], created["id"])
        self.assertTrue(items[0]["installed"])
        self.assertEqual(self.sut.change("inspect", created)["steps"], self.data["steps"])

    def test_open_board_sees_another_session_save_without_browsing_first(self) -> None:
        # Arrange
        opened = self.sut.change("create", self.data)
        updated = Library(self.profile).change("save", dict(opened, steps=["New instruction"]))

        # Act
        current = self.sut.change("inspect", dict(opened, since=opened["revision"]))

        # Assert
        self.assertEqual(current["revision"], updated["revision"])
        self.assertEqual(current["steps"], ["New instruction"])

    def test_standalone_copy_appears_once_the_last_required_file_arrives(self) -> None:
        # Arrange
        self.sut.change("create", self.data)
        copy = self.root / "copy"
        copy.mkdir()
        source = self.root / "review"
        shutil.copytree(source / "scripts", copy / "scripts")
        shutil.copyfile(source / "SKILL.md", copy / "SKILL.md")
        partial = self.sut.browse(self.location)
        shutil.copyfile(source / "skill.toml", copy / "skill.toml")

        # Act
        complete = self.sut.browse(self.location)

        # Assert
        self.assertEqual(partial["external"], [])
        self.assertEqual(complete["external"], ["copy"])

    def test_unrelated_folder_is_protected(self) -> None:
        # Arrange
        self._foreign_skill()

        # Act
        with self.assertRaises(ValueError):
            self.sut.change("create", dict(self.data, name="Foreign"))

        # Assert
        self.assertEqual((self.root / "foreign/SKILL.md").read_text(encoding="utf-8"), "Keep")

    def test_replacement_protects_external_edits(self) -> None:
        # Arrange
        draft = self.sut.change("create", self.data)
        path = self.root / "review"
        saved = self.sut.change("save", dict(draft, steps=["Replacement"]))
        entry = path / "SKILL.md"
        entry.write_text("External", encoding="utf-8")

        # Act
        with self.assertRaises(ValueError):
            self.sut.change("save", saved)

        # Assert
        self.assertFalse((path / "references/step-2.md").exists())
        self.assertEqual(entry.read_text(encoding="utf-8"), "External")

    def test_stale_session_rolls_back(self) -> None:
        # Arrange
        stale = Library(self.profile)
        self.sut.change("create", self.data)

        # Act
        with self.assertRaises(ValueError):
            stale.change("create", dict(self.data, name="Other"))

        # Assert
        self.assertFalse((self.root / "other").exists())

    def test_invalid_steps_leave_no_drafts_or_installations(self) -> None:
        # Arrange
        invalid: list[list[object]] = [[], [""], [{"python": " "}], [1], ["x"] * 51]

        # Act
        self._reject_steps(invalid)

        # Assert
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse(self.sut.file.exists())

    def _reject_steps(self, cases: list[list[object]]) -> None:
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.sut.change("create", dict(self.data, steps=value))

    def _foreign_skill(self) -> None:
        foreign = self.root / "foreign"
        foreign.mkdir()
        (foreign / "SKILL.md").write_text("Keep", encoding="utf-8")
