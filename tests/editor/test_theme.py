from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from teddypath.editor import Editor


class ThemeTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name)
        self.sut = Editor(self.profile)
        folder = self.profile / "skills"
        folder.mkdir()
        self.sut.library.configure("folder:" + str(folder))
        self.sut.library.change("create", {"name": "Notes", "steps": ["Read notes"]})

    def test_theme_is_profile_specific_and_independent_of_library(self) -> None:
        # Arrange
        before = self.sut.library.file.read_bytes()

        # Act
        self.sut.request("POST", "/theme", {"theme": "dark"})

        # Assert
        self.assertIn(b'data-theme="dark"', Editor(self.profile).html())
        self.assertIn(b'data-theme="light"', Editor(self.profile / "other").html())
        self.assertEqual(self.sut.library.file.read_bytes(), before)

    def test_unknown_theme_does_not_overwrite_preference(self) -> None:
        # Arrange
        self.sut.request("POST", "/theme", {"theme": "dark"})

        # Act
        with self.assertRaises(ValueError):
            self.sut.request("POST", "/theme", {"theme": "unknown"})

        # Assert
        self.assertIn(b'data-theme="dark"', Editor(self.profile).html())

    def test_switch_back_to_light_theme(self) -> None:
        # Arrange
        self.sut.request("POST", "/theme", {"theme": "dark"})
        before = self.sut.library.file.read_bytes()

        # Act
        self.sut.request("POST", "/theme", {"theme": "light"})

        # Assert
        self.assertIn(b'data-theme="light"', Editor(self.profile).html())
        self.assertEqual(self.sut.library.file.read_bytes(), before)
