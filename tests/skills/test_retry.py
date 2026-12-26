from dataclasses import replace
import json

from teddypath.runner import State

from .fixture import FORMAT, POSITIVE, StandaloneSkill


class ExecutionFailureTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy(self.data)
        self.checked = self.base / "checked"
        check = self.copy / "scripts/check-1.py"
        check.write_text('from pathlib import Path\nPath("checked").touch()\n', encoding="utf-8")

    def test_failed_execution_skips_the_verifier_and_offers_only_correctable_inputs(self) -> None:
        # Arrange
        missing = "document=missing.txt"

        # Act
        result = self.sut.start(missing, "title=Notes")

        # Assert
        failure = self._blocked(result)
        self.assertIn("Choose a text file", failure)
        self.assertIn("document=<value>", failure)
        self.assertNotIn("title=<value>", failure)
        self.assertNotIn("count", self._progress(0))
        self.assertFalse(self.checked.exists())

    def test_corrected_input_runs_the_verifier_before_continuing(self) -> None:
        # Arrange
        self._blocked(self.sut.start("document=missing.txt", "title=Notes"))

        # Act
        result = self.sut.next(f"document={self.document}")

        # Assert
        self.assertIn("4 words in Notes", self._stdout(result))
        self.assertTrue(self.checked.exists())


class MissingImplementationTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy(self.data)
        self.check = self.copy / "scripts/check-1.py"
        self.check.unlink()
        self.script = self.copy / "scripts/step-2.py"

    def test_missing_verifier_leaves_the_count_uncommitted(self) -> None:
        # Arrange
        binding = f"document={self.document}"

        # Act
        result = self.sut.start(binding, "title=Notes")

        # Assert
        self.assertIn("check-1.py", self._blocked(result))
        self.assertNotIn("count", self._progress(0))

    def test_failing_replacement_verifier_still_blocks_the_count(self) -> None:
        # Arrange
        self._blocked(self.sut.start(f"document={self.document}", "title=Notes"))
        self.check.write_text('import sys\nsys.exit("Wrong count")\n', encoding="utf-8")

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("Wrong count", self._blocked(result))
        self.assertNotIn("count", self._progress(0))

    def test_repaired_verifier_advances_only_to_the_missing_script(self) -> None:
        # Arrange
        self._repair_verifier()
        self.script.unlink()

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("step-2.py", self._blocked(result))
        self.assertEqual(self._progress(1)["count"], "4")

    def test_retry_cannot_change_an_already_consumed_input(self) -> None:
        # Arrange
        self._repair_verifier()
        self.script.unlink()
        self._blocked(self.sut.next())

        # Act
        result = self.sut.next("document=other")

        # Assert
        self.assertIn("earlier input", self._blocked(result))
        self.assertEqual(self._progress(1)["count"], "4")

    def test_restored_second_script_reuses_the_verified_count_without_rerunning_the_first(self) -> None:
        # Arrange
        self._repair_verifier()
        self.script.unlink()
        self._blocked(self.sut.next())
        self._blocked(self.sut.next("document=other"))
        self.script.write_text(FORMAT, encoding="utf-8")
        (self.copy / "scripts/step-1.py").unlink()

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("4 words in Notes", self._stdout(result))

    def _repair_verifier(self) -> None:
        self._blocked(self.sut.start(f"document={self.document}", "title=Notes"))
        self.check.write_text('import sys\nsys.exit("Wrong count")\n', encoding="utf-8")
        self._blocked(self.sut.next())
        self.check.write_text(POSITIVE, encoding="utf-8")


class IndependentRunTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy({"name": "Notes", "steps": [
            {"instruction": "Collect the notes.", "output": "notes"},
            {"script": "pass", "inputs": ["notes"], "output": "result", "verify": "pass"},
        ]})
        self.other = replace(self.sut, directory=self.base / "second")
        self.other.directory.mkdir()
        self._stdout(self.sut.start())
        self._stdout(self.other.start())

    def test_empty_required_output_keeps_only_the_current_runs_answer(self) -> None:
        # Arrange
        other_state = self.other.directory / "state.json"

        # Act
        result = self.sut.next("notes=Walked home")

        # Assert
        self.assertIn("Expected a value", self._blocked(result))
        self.assertEqual(self._progress(1), {"notes": "Walked home"})
        untouched: State = json.loads(other_state.read_bytes())
        self.assertEqual(untouched["values"], {})

    def test_repaired_script_resumes_each_run_with_its_own_answer(self) -> None:
        # Arrange
        self._blocked(self.sut.next("notes=Walked home"))
        script = self.copy / "scripts/step-2.py"
        script.write_text("import sys\nprint(sys.argv[1])\n", encoding="utf-8")
        resumed = self._stdout(self.sut.next())
        sut = self.other

        # Act
        result = sut.next("notes=Saw a robin")

        # Assert
        self.assertIn("Walked home", resumed)
        self.assertIn("Saw a robin", self._stdout(result))
