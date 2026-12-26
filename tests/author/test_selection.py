from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
from unittest.mock import patch

from teddypath.author.command import AuthorCommand
from tests.library.fixture import LocalLibrary


class FolderSelectionTests(LocalLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.library.configure(self.location)
        self.library.change("create", self.data)
        self.drafts = self.library.file.read_bytes()
        self.plan = (self.root / "review" / "skill.toml").read_bytes()
        self.other = self.base / "Other skills"
        self.batch = self.base / "steps.json"
        self.batch.write_text('["Last step"]', encoding="utf-8")
        self.sut = replace(AuthorCommand.create(), directory=self.profile)
        self.output = StringIO()
        self.errors = StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.enterContext(redirect_stderr(self.errors))

    def test_create_cannot_publish_after_a_folder_switch(self) -> None:
        # Arrange
        command = ["create", "New", "--steps-file", str(self.batch)]
        self.enterContext(patch.object(Path, "read_text", side_effect=self._switch_folder))

        # Act
        status = self.sut.run(command)

        # Assert
        self._rejected(status, "folder has changed")
        self.assertFalse((self.root / "new").exists())
        self.assertEqual(list(self.other.iterdir()), [])

    def test_append_cannot_publish_after_a_folder_switch(self) -> None:
        # Arrange
        command = ["append", "Review", "--steps-file", str(self.batch)]
        self.enterContext(patch.object(Path, "read_text", side_effect=self._switch_folder))

        # Act
        status = self.sut.run(command)

        # Assert
        self._rejected(status, "folder has changed")
        self.assertEqual((self.root / "review" / "skill.toml").read_bytes(), self.plan)
        self.assertEqual(list(self.other.iterdir()), [])

    def test_create_does_not_recreate_a_moved_folder(self) -> None:
        # Arrange
        command = ["create", "New", "--steps-file", str(self.batch)]
        self.enterContext(patch.object(Path, "read_text", side_effect=self._move_folder))

        # Act
        status = self.sut.run(command)

        # Assert
        self._rejected(status, "existing local folder")
        self.assertFalse(self.root.exists())
        self.assertFalse((self.other / "new").exists())

    def test_append_does_not_recreate_a_moved_folder(self) -> None:
        # Arrange
        command = ["append", "Review", "--steps-file", str(self.batch)]
        self.enterContext(patch.object(Path, "read_text", side_effect=self._move_folder))

        # Act
        status = self.sut.run(command)

        # Assert
        self._rejected(status, "existing local folder")
        self.assertFalse(self.root.exists())
        self.assertEqual((self.other / "review" / "skill.toml").read_bytes(), self.plan)

    def _switch_folder(self, *, encoding: str) -> str:
        self.other.mkdir()
        self.library.configure(f"folder:{self.other}")
        return self.batch.read_bytes().decode(encoding)

    def _move_folder(self, *, encoding: str) -> str:
        self.root.rename(self.other)
        return self.batch.read_bytes().decode(encoding)

    def _rejected(self, status: int, message: str) -> None:
        self.assertEqual(status, 1)
        self.assertEqual(self.output.getvalue(), "")
        self.assertIn(message, json.loads(self.errors.getvalue())["error"])
        self.assertEqual(self.library.file.read_bytes(), self.drafts)
