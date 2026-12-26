from .fixture import LocalLibrary
from teddypath.library import Library


class LocationTests(LocalLibrary):
    def test_profile_starts_without_a_folder(self) -> None:
        # Arrange
        sut = self.library

        # Act
        selected = sut.saved_location()

        # Assert
        self.assertIsNone(selected)

    def test_setup_required_before_create(self) -> None:
        # Arrange
        sut = self.library

        # Act
        with self.assertRaises(ValueError):
            sut.change("create", self.data)

        # Assert
        self.assertFalse(sut.file.exists())

    def test_folder_is_private_to_the_profile(self) -> None:
        # Arrange
        sut = self.library

        # Act
        sut.configure(self.location)

        # Assert
        self.assertEqual(Library(self.profile).saved_location(), self.location)
        self.assertIsNone(Library(self.base / "other").saved_location())

    def test_rejected_folder_keeps_the_previous_choice(self) -> None:
        # Arrange
        sut = self.library
        sut.configure(self.location)

        # Act
        with self.assertRaises(ValueError):
            sut.configure(self.location + "-missing")

        # Assert
        self.assertEqual(sut.saved_location(), self.location)
