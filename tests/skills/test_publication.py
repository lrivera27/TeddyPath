from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Final
from unittest.mock import patch

from teddypath.library import Library

from .fixture import SkillLibrary, folder_bytes


WRITE_DRAFT: Final = "teddypath.library.commit_change.commit_change_use_case.write_json"


class ConcurrentPublicationTests(SkillLibrary):
    def test_only_one_session_can_publish_from_the_same_snapshot(self) -> None:
        # Arrange
        self.ready = Barrier(2, timeout=10)
        sut = self._publish

        # Act
        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = sum(pool.map(sut, ["First", "Second"]))

        # Assert
        self.assertEqual(winners, 1)
        saved = Library(self.profile).skills
        self.assertEqual(len(saved), 1)
        publication = (saved[0]["name"], list(self.folder.iterdir()))
        self.assertIn(publication, [("First", [self.folder / "first"]), ("Second", [self.folder / "second"])])

    def _publish(self, name: str) -> bool:
        session = Library(self.profile)
        self.ready.wait()
        try:
            session.change("create", {"name": name, "steps": ["Summarize."]})
        except ValueError as error:
            self.assertRegex(str(error), "lock the library|another session")
            return False

        return True


class ExportCopyTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.portable = self.base / "Portable"
        self.portable.mkdir()
        self.target = f"folder:{self.portable}"
        saved = self.library.change("create", self.data)
        self.request = dict(saved, export=self.target, description="A copy")

    def test_export_writes_only_the_copy_and_keeps_the_selected_library(self) -> None:
        # Arrange
        sut = self.library

        # Act
        exported = sut.change("save", self.request)

        # Assert
        self.assertEqual(sut.saved_location(), self.location)
        self.assertIn("A copy", (self.portable / "count-words/SKILL.md").read_text(encoding="utf-8"))
        self.assertNotIn("A copy", (self.folder / "count-words/SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue(exported["pending"])

    def test_repeated_export_cannot_overwrite_an_existing_copy(self) -> None:
        # Arrange
        sut = self.library
        exported = sut.change("save", self.request)
        before = folder_bytes(self.portable)

        # Act
        with self.assertRaisesRegex(ValueError, "exists"):
            sut.change("save", dict(exported, export=self.target))

        # Assert
        self.assertEqual(folder_bytes(self.portable), before)

    def test_the_exported_copy_is_discovered_as_external(self) -> None:
        # Arrange
        sut = self.library
        sut.change("save", self.request)

        # Act
        listing = sut.browse(self.target)

        # Assert
        self.assertEqual(listing["external"], ["count-words"])

    def test_export_does_not_allow_a_preview_to_change_the_installed_folder_name(self) -> None:
        # Arrange
        sut = self.library
        exported = sut.change("save", self.request)
        before = sut.file.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "folder name"):
            sut.change("save", dict(exported, name="Different", preview=True))

        # Assert
        self.assertEqual(sut.file.read_bytes(), before)


class ReplacementTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        saved = self.library.change("create", self.data)
        self.root = self.folder / "count-words"
        self.replacement = dict(saved, steps=["New instruction"])

    def test_failed_draft_write_restores_the_installed_files_byte_for_byte(self) -> None:
        # Arrange
        sut = self.library
        before = folder_bytes(self.root)
        original = sut.file.read_bytes()

        # Act
        with patch(WRITE_DRAFT, side_effect=OSError("Disk full")), self.assertRaisesRegex(OSError, "Disk full"):
            sut.change("save", self.replacement)

        # Assert
        self.assertEqual(folder_bytes(self.root), before)
        self.assertEqual(sut.file.read_bytes(), original)

    def test_cleanup_failure_keeps_the_completed_revision_usable(self) -> None:
        # Arrange
        sut = self.library
        cleanup = "teddypath.library.commit_change.publication.rmtree"

        # Act
        with patch(cleanup, side_effect=PermissionError("In use")), self.assertLogs(level="WARNING") as warnings:
            saved = sut.change("save", self.replacement)

        # Assert
        self.assertIn("In use", warnings.output[0])
        self.assertEqual(Library(self.profile).change("inspect", saved), sut.change("inspect", saved))
        self.assertIn("New instruction", (self.root / "skill.toml").read_text(encoding="utf-8"))
        self.assertEqual(sut.browse(self.location)["external"], [])
        self.assertEqual(sut.change("save", saved)["steps"], ["New instruction"])

    def test_replacement_preserves_an_extra_file_at_the_skill_root(self) -> None:
        # Arrange
        sut = self.library
        path = self.root / "extra.txt"
        path.write_text("Keep this", encoding="utf-8")

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.replacement)

        # Assert
        self.assertEqual(path.read_text(encoding="utf-8"), "Keep this")

    def test_replacement_preserves_an_extra_script(self) -> None:
        # Arrange
        sut = self.library
        path = self.root / "scripts/extra.py"
        path.write_text("Keep this", encoding="utf-8")

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.replacement)

        # Assert
        self.assertEqual(path.read_text(encoding="utf-8"), "Keep this")

    def test_replacement_preserves_an_edited_script(self) -> None:
        # Arrange
        sut = self.library
        path = self.root / "scripts/step-1.py"
        path.write_text("Keep this", encoding="utf-8")

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.replacement)

        # Assert
        self.assertEqual(path.read_text(encoding="utf-8"), "Keep this")

    def test_replacement_preserves_an_edited_plan(self) -> None:
        # Arrange
        sut = self.library
        path = self.root / "skill.toml"
        path.write_text("Keep this", encoding="utf-8")

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.replacement)

        # Assert
        self.assertEqual(path.read_text(encoding="utf-8"), "Keep this")

    def test_retry_after_draft_failure_removes_obsolete_scripts_and_verifiers(self) -> None:
        # Arrange
        sut = self.library
        scripts = self.root / "scripts"
        with patch(WRITE_DRAFT, side_effect=OSError("Disk full")), self.assertRaisesRegex(OSError, "Disk full"):
            sut.change("save", self.replacement)

        # Act
        sut.change("save", self.replacement)

        # Assert
        self.assertEqual(list(scripts.iterdir()), [scripts / "run.py"])
        self.assertIn("New instruction", (self.root / "skill.toml").read_text(encoding="utf-8"))
        self.assertNotIn("New instruction", (self.root / "SKILL.md").read_text(encoding="utf-8"))
