import subprocess
from unittest.mock import patch

from teddypath.package import ENTRY, package, source_files
from teddypath.updates import UpdateSession
from teddypath.updates.check.fetch_main import FetchMainUseCase
from teddypath.updates.git import PROJECT, git

from .fixture import LocalReleases


class CheckUpdateTests(LocalReleases):
    def test_offers_the_exact_comparison_without_installing(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        original = self.entry.read_bytes()
        comparison = f"{PROJECT}/compare/{self.base}...{self.latest}"

        # Act
        result = self._finish(sut, "check")

        # Assert
        self.assertEqual(result["state"], "available", result)
        self.assertEqual(result["subject"], "A better editor")
        self.assertEqual(result["compare"], comparison)
        self.assertEqual(self.entry.read_bytes(), original)

    def test_failed_check_can_be_retried(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        with patch.object(FetchMainUseCase, "_fetch", side_effect=subprocess.TimeoutExpired("git", 1)):
            failed = self._finish(sut, "check")

        # Act
        retried = self._finish(sut, "check")

        # Assert
        self.assertIn("connection", failed["message"])
        self.assertEqual(retried["state"], "available")
        self.assertEqual(retried["message"], "")

    def test_external_change_stops_before_fetch(self) -> None:
        # Arrange
        sut = UpdateSession(self.entry, self.profile, restart=False)
        self.entry.write_bytes(package(source_files(self.work), self.base))

        # Act
        with patch.object(FetchMainUseCase, "_fetch") as fetch:
            result = self._finish(sut, "check")

        # Assert
        self.assertIn("changed", result["message"])
        fetch.assert_not_called()

    def test_modified_archive_is_protected_even_with_version_stamp(self) -> None:
        # Arrange
        self.entry.write_bytes(package(source_files(self.work), self.base))
        sut = UpdateSession(self.entry, self.profile, restart=False)

        # Act
        result = self._finish(sut, "check")

        # Assert
        self.assertEqual(result["state"], "unrecognized")

    def test_unstamped_copy_is_identified_from_matching_files(self) -> None:
        # Arrange
        self.entry.write_bytes(package(source_files(self.work), ""))
        sut = UpdateSession(self.entry, self.profile, restart=False)

        # Act
        result = self._finish(sut, "check")

        # Assert
        self.assertEqual(result["state"], "current")
        self.assertEqual(result["current"], self.latest)

    def test_branch_other_than_main_stays_local(self) -> None:
        # Arrange
        git(self.work, "switch", "-qc", "development")
        sut = UpdateSession(self.work / ENTRY, self.profile, restart=False)

        # Act
        result = sut.request("GET", "/updates", {})

        # Assert
        self.assertEqual(result["state"], "local")
