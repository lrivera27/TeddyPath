from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from teddypath.updates import UpdateSession
from teddypath.updates.checkout import build_revision

from .fixture import LocalReleases


class InstallUpdateTests(LocalReleases):
    def test_rejects_an_unreviewed_revision(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        self._finish(sut, "check")
        original = self.entry.read_bytes()

        # Act
        with self.assertRaisesRegex(ValueError, "review"):
            sut.request("POST", "/updates/install", {"revision": self.base})

        # Assert
        self.assertEqual(self.entry.read_bytes(), original)

    def test_rejects_main_moving_after_review(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        reviewed = self._finish(sut, "check")
        original = self.entry.read_bytes()
        self.latest = self.base

        # Act
        result = self._finish(sut, "install", reviewed["latest"])

        # Assert
        self.assertIn("changed", result["message"])
        self.assertEqual(self.entry.read_bytes(), original)

    def test_portable_update_preserves_preferences(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        sut.request("POST", "/updates/auto", {"enabled": True})
        self._finish(sut, "check")

        # Act
        result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertEqual(result["state"], "installed", result)
        with ZipFile(self.entry) as app:
            self.assertTrue(app.read("teddypath/app.js").endswith(b"// A better editor\n"))
        updated = UpdateSession(self.entry, self.profile, restart=False)
        self.assertTrue(updated.auto)
        self.assertEqual(self._finish(updated, "check")["state"], "current")

    def test_portable_restart_failure_restores_previous_bytes(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=True)
        self._finish(sut, "check")
        original = self.entry.read_bytes()

        # Act
        with patch("teddypath.updates.install.replace_portable.restart", return_value=None):
            result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertIn("restored", result["message"])
        self.assertEqual(self.entry.read_bytes(), original)

    def test_restart_failure_preserves_intervening_changes(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=True)
        self._finish(sut, "check")

        def change_before_restart(entry: Path) -> None:
            entry.write_bytes(b"another copy")

        # Act
        with patch("teddypath.updates.install.replace_portable.restart", side_effect=change_before_restart):
            result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertIn("changed", result["message"])
        self.assertEqual(self.entry.read_bytes(), b"another copy")

    def test_checkout_with_local_edits_is_left_untouched(self) -> None:
        # Arrange
        sut = self._checkout()
        self._finish(sut, "check")
        notes = self.work / "teddypath/local.js"
        notes.write_text("keep", encoding="utf-8")

        # Act
        result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertIn("local edits", result["message"])
        self.assertEqual(build_revision(self.work), "")
        self.assertEqual(notes.read_text(encoding="utf-8"), "keep")

    def test_clean_checkout_fast_forwards_to_reviewed_revision(self) -> None:
        # Arrange
        sut = self._checkout()
        self._finish(sut, "check")

        # Act
        result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertEqual(result["state"], "installed", result)
        self.assertEqual(build_revision(self.work), self.latest)

    def test_incomplete_release_cannot_fast_forward_a_clean_checkout(self) -> None:
        # Arrange
        (self.work / "teddypath/board.js").unlink()
        self.latest = self._revision("Missing board asset")
        sut = self._checkout()
        self._finish(sut, "check")

        # Act
        result = self._finish(sut, "install", self.latest)

        # Assert
        self.assertIn("verify", result["message"])
        self.assertEqual(build_revision(self.work), self.base)
