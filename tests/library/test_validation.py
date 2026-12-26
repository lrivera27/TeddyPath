import json

from teddypath.library import Library

from .fixture import LocalLibrary


class ValidationTests(LocalLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self.library
        self.sut.configure(self.location)
        self.original = self.sut.change("create", dict(self.data, draft=True))
        self.before = self.sut.file.read_bytes()

    def test_ambiguous_identity_does_not_replace_a_second_draft(self) -> None:
        # Arrange
        entry = self.sut.skills[0]
        duplicate = dict(entry, name="Other", steps=["Keep this step"])
        content = json.dumps({"skills": [entry, duplicate]}).encode("utf-8")
        self.sut.file.write_bytes(content)

        # Act
        with self.assertRaisesRegex(ValueError, "Duplicate draft identity"):
            Library(self.profile)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), content)

    def test_duplicate_name_precedes_step_validation(self) -> None:
        # Arrange
        data = dict(self.data, steps=[""])

        # Act
        with self.assertRaisesRegex(ValueError, "different skill name"):
            self.sut.change("create", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)

    def test_saved_folder_cannot_direct_an_import_outside_the_library(self) -> None:
        # Arrange
        entry = self.sut.skills[0]
        invalid = dict(entry, installed=dict(self.data, slug="../other-location", manifest={}))
        content = json.dumps({"skills": [invalid]}).encode("utf-8")
        self.sut.file.write_bytes(content)

        # Act
        with self.assertRaisesRegex(ValueError, "installed skill folder"):
            Library(self.profile)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), content)

    def test_null_working_board_cannot_discard_edits_on_restore(self) -> None:
        # Arrange
        data = dict(self.original, version=1, working=None)

        # Act
        with self.assertRaisesRegex(ValueError, "working draft"):
            self.sut.change("restore", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)

    def test_invalid_name_precedes_export_destination(self) -> None:
        # Arrange
        data = dict(self.data, name="", export="bad")

        # Act
        with self.assertRaisesRegex(ValueError, "skill name"):
            self.sut.change("create", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)

    def test_invalid_step_precedes_checkpoint_label(self) -> None:
        # Arrange
        data = dict(self.original, steps=[""], label=42)

        # Act
        with self.assertRaisesRegex(ValueError, "Step 1"):
            self.sut.change("save", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)

    def test_missing_version_precedes_unsaved_edits(self) -> None:
        # Arrange
        data = dict(self.original, version=42, working=None)

        # Act
        with self.assertRaisesRegex(ValueError, "existing version"):
            self.sut.change("restore", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)

    def test_invalid_grid_precedes_layout(self) -> None:
        # Arrange
        data = dict(self.original, snap="bad", layout=[])

        # Act
        with self.assertRaisesRegex(ValueError, "grid setting"):
            self.sut.change("layout", data)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), self.before)
