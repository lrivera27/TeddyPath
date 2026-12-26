from teddypath.library import Library

from .fixture import SkillLibrary


class UnfinishedDraftTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.steps: list[object] = ["", {"script": "print(", "verify": ""}]
        self.draft = self.library.change("create", {"name": "New skill", "draft": True, "steps": self.steps})
        self.sut = Library(self.profile)

    def test_reopening_an_unfinished_draft_preserves_the_missing_values(self) -> None:
        # Arrange
        expected = self.steps

        # Act
        opened = self.sut.change("inspect", self.draft)

        # Assert
        self.assertEqual(opened["steps"], expected)

    def test_start_reports_the_first_incomplete_step(self) -> None:
        # Arrange
        before = self.sut.file.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "Step 1"):
            self.sut.change("start", self.draft)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)

    def test_file_preview_rejects_an_incomplete_step(self) -> None:
        # Arrange
        before = self.sut.file.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "Step 1"):
            self.sut.change("files", self.draft)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_install_cannot_publish_an_incomplete_step(self) -> None:
        # Arrange
        before = self.sut.file.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "Step 1"):
            self.sut.change("save", self.draft)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_repairing_only_the_first_step_exposes_the_second_failure(self) -> None:
        # Arrange
        partial = dict(self.draft, steps=["Read", self.steps[1]])

        # Act
        with self.assertRaisesRegex(ValueError, "Step 2"):
            self.sut.change("save", partial)

        # Assert
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_completed_draft_can_be_installed_after_rejection(self) -> None:
        # Arrange
        with self.assertRaisesRegex(ValueError, "Step 2"):
            self.sut.change("save", dict(self.draft, steps=["Read", self.steps[1]]))
        repaired = dict(self.draft, steps=["Read", "Report"])

        # Act
        self.sut.change("save", repaired)

        # Assert
        self.assertTrue((self.folder / "new-skill/SKILL.md").exists())
