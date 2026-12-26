import shutil

from teddypath.library import Library

from .fixture import LocalLibrary


class SessionTests(LocalLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self.library
        self.sut.configure(self.location)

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
