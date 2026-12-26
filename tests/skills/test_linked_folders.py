import errno
import sys
from typing import Final
import unittest

from teddypath.library import Library

from .fixture import COUNT, SkillLibrary

if sys.platform == "win32":
    import _winapi


ERROR_PRIVILEGE_NOT_HELD: Final = 1314


class LinkedScriptsTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.saved = self.library.change("create", self.data)
        self.scripts = self.folder / "count-words/scripts"
        self.moved = self.base / "elsewhere"
        self.scripts.rename(self.moved)

    def test_discovery_ignores_a_symbolic_link_to_scripts(self) -> None:
        # Arrange
        self._symlink()
        sut = Library(self.base / "other")

        # Act
        listing = sut.browse(self.location)

        # Assert
        self.assertEqual(listing["external"], [])

    def test_save_preserves_scripts_behind_a_symbolic_link(self) -> None:
        # Arrange
        self._symlink()
        sut = self.library

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.saved)

        # Assert
        self.assertEqual((self.moved / "step-1.py").read_text(encoding="utf-8"), COUNT)

    @unittest.skipUnless(sys.platform == "win32", "Windows directory junctions")
    def test_discovery_ignores_a_junction_to_scripts(self) -> None:
        # Arrange
        self._junction()
        sut = Library(self.base / "other")

        # Act
        listing = sut.browse(self.location)

        # Assert
        self.assertEqual(listing["external"], [])

    @unittest.skipUnless(sys.platform == "win32", "Windows directory junctions")
    def test_save_preserves_scripts_behind_a_junction(self) -> None:
        # Arrange
        self._junction()
        sut = self.library

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            sut.change("save", self.saved)

        # Assert
        self.assertEqual((self.moved / "step-1.py").read_text(encoding="utf-8"), COUNT)

    def _symlink(self) -> None:
        try:
            self.scripts.symlink_to(self.moved, target_is_directory=True)
        except OSError as error:
            unavailable = error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP)
            if unavailable or getattr(error, "winerror", None) == ERROR_PRIVILEGE_NOT_HELD:
                self.skipTest(str(error))
            raise

    def _junction(self) -> None:
        _winapi.CreateJunction(str(self.moved), str(self.scripts))
        self.addCleanup(self.scripts.rmdir)
        self.assertTrue(self.scripts.samefile(self.moved))
