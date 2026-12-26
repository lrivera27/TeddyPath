from dataclasses import replace

from .fixture import StandaloneSkill


class RunStateTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy(self.data)
        self.plan = self.copy / "skill.toml"
        self.original = self.plan.read_text(encoding="utf-8")

    def test_escaped_script_is_blocked_without_execution_or_progress(self) -> None:
        # Arrange
        self._redirect_script()

        # Act
        result = self.sut.start("document=a", "title=b")

        # Assert
        self.assertIn("script", self._blocked(result))
        self.assertFalse((self.base / "ran").exists())
        self._progress(0)

    def test_retry_refuses_to_continue_under_a_different_plan(self) -> None:
        # Arrange
        self._redirect_script()
        self._blocked(self.sut.start("document=a", "title=b"))
        self.plan.write_text(self.original, encoding="utf-8")

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("different plan", self._blocked(result))

    def test_null_checkpoint_cannot_be_resumed(self) -> None:
        # Arrange
        self.state.write_text("null", encoding="utf-8")

        # Act
        result = self.sut.next()

        # Assert
        self._blocked(result)
        self.assertEqual(self.state.read_text(encoding="utf-8"), "null")

    def test_start_refuses_to_write_state_inside_the_skill(self) -> None:
        # Arrange
        sut = replace(self.sut, directory=self.copy)

        # Act
        result = sut.start("document=a", "title=b")

        # Assert
        self.assertIn("outside", self._blocked(result))
        self.assertFalse((self.copy / "state.json").exists())

    def _redirect_script(self) -> None:
        outside = self.base / "outside.py"
        outside.write_text('from pathlib import Path\nPath("ran").touch()', encoding="utf-8")
        escaped = self.original.replace("scripts/step-1.py", "../outside.py")
        self.plan.write_text(escaped, encoding="utf-8")
