import json
from pathlib import Path
import shutil
from typing import TypedDict

from .fixture import COUNT, SkillRun, StandaloneSkill, folder_bytes


class _Settings(TypedDict):
    file: str
    paths: dict[str, str]
    missing: list[str]


class LocalPathTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy({"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})
        self.binding = f"document={self.document}"

    def test_config_stores_defaults_in_the_local_profile(self) -> None:
        # Arrange
        directory = self.base / "TeddyPath" / "paths"

        # Act
        result = self.sut.command("config", self.binding)

        # Assert
        saved: _Settings = json.loads(self._stdout(result))
        self.assertEqual(saved["paths"], {"document": str(self.document)})
        self.assertEqual(saved["missing"], [])
        self.assertTrue(Path(saved["file"]).is_relative_to(directory))

    def test_start_fills_in_a_missing_value_from_the_local_profile(self) -> None:
        # Arrange
        self._stdout(self.sut.command("config", self.binding))

        # Act
        result = self.sut.start()

        # Assert
        self.assertEqual(self._stdout(result), "4\n")

    def test_explicit_value_overrides_the_saved_path_for_only_one_run(self) -> None:
        # Arrange
        self._stdout(self.sut.command("config", self.binding))
        settings = self.base / "TeddyPath" / "paths"
        before = folder_bytes(settings)
        other = self.base / "short.txt"
        other.write_text("one", encoding="utf-8")

        # Act
        result = self.sut.command("start", f"document={other}")

        # Assert
        self.assertEqual(self._stdout(result), "1\n")
        self.assertEqual(folder_bytes(settings), before)

    def test_unknown_option_leaves_the_saved_paths_intact(self) -> None:
        # Arrange
        saved: _Settings = json.loads(self._stdout(self.sut.command("config", self.binding)))
        failure = self._blocked(self.sut.command("config", "unknown=bad"))

        # Act
        result = self.sut.command("config")

        # Assert
        self.assertIn("Expected", failure)
        self.assertEqual(json.loads(self._stdout(result)), saved)

    def test_another_copy_cannot_inherit_the_original_path(self) -> None:
        # Arrange
        self._stdout(self.sut.command("config", self.binding))
        clone = shutil.copytree(self.copy, self.base / "Copy")
        sut = SkillRun(self.base, clone, self.run_dir)

        # Act
        result = sut.command("start")

        # Assert
        self.assertIn("document", self._blocked(result))

    def test_start_requires_a_value_after_clearing_defaults(self) -> None:
        # Arrange
        self._stdout(self.sut.command("config", self.binding))
        self._stdout(self.sut.command("config", "--clear"))

        # Act
        result = self.sut.command("start")

        # Assert
        self.assertIn("document", self._blocked(result))


class SharedPathTests(StandaloneSkill):
    def test_one_path_edit_reaches_every_card_without_changing_the_skill_or_other_defaults(self) -> None:
        # Arrange
        sut = self._copy({"name": "Build", "steps": [
            {"instruction": "Inspect", "inputs": ["repo", "workspace"], "output": "report"},
            {"instruction": "Explain", "inputs": ["repo", "report"]},
        ]})
        before = folder_bytes(self.copy)
        older = self.base / "previous"
        current = self.base / "new repo"
        workspace = self.base / "workspace"
        self._stdout(sut.command("config", f"repo={older}", f"workspace={workspace}"))

        # Act
        updated: _Settings = json.loads(self._stdout(sut.command("config", f"repo={current}")))

        # Assert
        self.assertEqual(updated["paths"], {"repo": str(current), "workspace": str(workspace)})
        self.assertIn(str(current), self._stdout(sut.start("--compact")))
        self.assertIn(str(current), self._stdout(sut.next("report=done")))
        self.assertEqual(folder_bytes(self.copy), before)
