"""Black-box checks for the independent orders CSV example and its transcript."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final
import unittest


EXAMPLES: Final = Path(__file__).resolve().parents[1] / "examples"
ORIGINAL: Final = EXAMPLES / "duplicate-check"
PASSED_INPUT: Final = "Passed: Choose the orders file\n"
REPORT: Final = {"rows": 6, "extra_rows": 2, "repeated_ids": ["A102", "A104"]}
MARK: Final = 'from pathlib import Path\nPath("ran").touch()\n'
VERIFY: Final = 'from pathlib import Path\nPath("verified").touch()\n'


class RunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory(prefix="Runner copy ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.skill = shutil.copytree(ORIGINAL, self.root / "skill")
        self.steps = self.skill / "steps"
        self.file = self.root / "state.json"
        self.sample = shutil.copyfile(EXAMPLES / "demo" / "orders.csv", self.root / "local orders.csv")
        self.sut = self.skill / "runner.py"

    def _command(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(self.sut), *args],
            cwd=self.root, env=dict(os.environ, PATH=""), capture_output=True, text=True, encoding="utf-8", timeout=10,
        )

    def _start(self) -> None:
        result = self._command("start", "--directory", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)

    def _next(self, *args: Path) -> subprocess.CompletedProcess[str]:
        return self._command("next", str(self.root), *map(str, args))

    def _state(self) -> dict[str, object]:
        state: dict[str, object] = json.loads(self.file.read_text(encoding="utf-8"))
        return state

    def _replace(self, original: str, replacement: str) -> None:
        config = self.skill / "skill.toml"
        text = config.read_text(encoding="utf-8")
        self.assertIn(original, text)
        config.write_text(text.replace(original, replacement), encoding="utf-8")

    def _pending_count(self, result: subprocess.CompletedProcess[str], message: str) -> None:
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, PASSED_INPUT)
        self.assertTrue(result.stderr.startswith("BLOCKED:"), result.stderr)
        self.assertIn(message, result.stderr)
        self.assertEqual(self._state(), {"index": 1, "csv": str(self.sample)})

    def _reject_then_restore(self, script: str, message: str) -> None:
        self._start()
        path = self.steps / script
        path.write_text(f'import sys\nsys.exit("{message}")\n', encoding="utf-8")
        self._pending_count(self._next(self.sample), message)
        shutil.copyfile(ORIGINAL / "steps" / script, path)

    def _await_report(self) -> None:
        self._start()
        result = self._next(self.sample)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self._state()["index"], 2)

    def test_start_discloses_only_the_first_instruction(self) -> None:
        # Arrange
        directory = str(self.root)

        # Act
        result = self._command("start", "--directory", directory)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, f"{directory}\n1. Choose the orders file\n"
                         "Use the orders CSV supplied by the user. If missing, ask for it. Pass its path to next.\n")
        self.assertEqual(self._state(), {"index": 0})

    def test_start_rejects_progress_inside_the_skill(self) -> None:
        # Arrange
        directory = str(self.skill)

        # Act
        result = self._command("start", "--directory", directory)

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside the skill", result.stderr)
        self.assertFalse((self.skill / "state.json").exists())

    def test_redirected_start_reports_a_unicode_checkpoint_directory(self) -> None:
        # Arrange
        directory = self.root / "雪 🐻"
        directory.mkdir()
        command = [sys.executable, "-S", "-B", str(self.sut), "start", "--directory", str(directory)]
        env = dict(os.environ, PYTHONIOENCODING="ascii", PATH="")

        # Act
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, timeout=10)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8").splitlines()[0], str(directory))
        self.assertTrue((directory / "state.json").is_file())
        self.assertEqual(result.stderr, b"")

    def test_invalid_progress_does_not_select_a_step(self) -> None:
        # Arrange
        self.file.write_text('{"index": -1}', encoding="utf-8")

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "BLOCKED: Invalid run progress.\n")
        self.assertEqual(result.stdout, "")
        self.assertEqual(self._state(), {"index": -1})

    def test_required_input_precedes_verification(self) -> None:
        # Arrange
        self._start()
        (self.steps / "check_input.py").unlink()

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "BLOCKED: No CSV supplied. Choose an orders CSV and retry.\n")
        self.assertEqual(self._state(), {"index": 0})

    def test_missing_input_verifier_keeps_csv_uncommitted(self) -> None:
        # Arrange
        self._start()
        (self.steps / "check_input.py").unlink()

        # Act
        result = self._next(self.sample)

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "BLOCKED: Missing script: steps/check_input.py\n")
        self.assertEqual(self._state(), {"index": 0})

    def test_invalid_later_step_preserves_the_verified_input(self) -> None:
        # Arrange
        self._replace('mode = "python"', 'mode = "unknown"')
        self._start()

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "Expected a model or Python step.")

    def test_missing_python_operation_leaves_step_pending(self) -> None:
        # Arrange
        self._start()
        self._replace('execute = "steps/count.py"', "")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "execute")

    def test_python_file_outside_steps_is_never_executed(self) -> None:
        # Arrange
        self._start()
        (self.root / "outside.py").write_text(MARK, encoding="utf-8")
        self._replace("steps/count.py", "../outside.py")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "inside steps for execute")
        self.assertFalse((self.root / "ran").exists())

    def test_absolute_verifier_is_rejected_before_the_counter_runs(self) -> None:
        # Arrange
        self._start()
        outside = self.root / "outside.py"
        outside.write_text(VERIFY, encoding="utf-8")
        (self.steps / "count.py").write_text(MARK, encoding="utf-8")
        self._replace("steps/check_result.py", outside.as_posix())

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "inside steps for verify")
        self.assertFalse((self.root / "ran").exists())
        self.assertFalse((self.root / "verified").exists())

    def test_wrong_script_extension_is_rejected(self) -> None:
        # Arrange
        self._start()
        (self.steps / "count.txt").write_text(MARK, encoding="utf-8")
        self._replace("steps/count.py", "steps/count.txt")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "inside steps for execute")
        self.assertFalse((self.root / "ran").exists())

    def test_configured_blank_verifier_is_not_treated_as_absent(self) -> None:
        # Arrange
        self._start()
        self._replace("steps/check_result.py", "")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "script path for verify")

    def test_non_string_verifier_blocks_only_its_own_step(self) -> None:
        # Arrange
        self._start()
        self._replace('verify = "steps/check_result.py"', 'verify = false')
        (self.steps / "count.py").write_text(MARK, encoding="utf-8")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "script path for verify")
        self.assertFalse((self.root / "ran").exists())

    def test_execution_failure_skips_verifier(self) -> None:
        # Arrange
        self._start()
        (self.steps / "count.py").write_text('import sys\nsys.exit("Counting failed")\n', encoding="utf-8")
        (self.steps / "check_result.py").write_text(VERIFY, encoding="utf-8")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "Counting failed")
        self.assertFalse((self.root / "verified").exists())

    def test_retry_executes_the_pending_counter_and_verifies_it(self) -> None:
        # Arrange
        (self.steps / "check_result.py").write_text(VERIFY, encoding="utf-8")
        self._reject_then_restore("count.py", "Counting failed")

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "verified").exists())
        self.assertIn("Explain the result", result.stdout)
        self.assertEqual(self._state()["index"], 2)

    def test_invalid_report_is_rejected_before_verification(self) -> None:
        # Arrange
        self._start()
        (self.steps / "count.py").write_text("print('not json')", encoding="utf-8")
        (self.steps / "check_result.py").write_text(VERIFY, encoding="utf-8")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "Invalid report")
        self.assertFalse((self.root / "verified").exists())

    def test_failed_verification_discards_the_report(self) -> None:
        # Arrange
        self._start()
        (self.steps / "check_result.py").write_text('import sys\nsys.exit("Report rejected")\n', encoding="utf-8")

        # Act
        result = self._next(self.sample)

        # Assert
        self._pending_count(result, "Report rejected")

    def test_retry_after_failed_verification_returns_the_report(self) -> None:
        # Arrange
        self._reject_then_restore("check_result.py", "Report rejected")

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Passed: Count duplicate orders\n3. Explain the result\n"
                         "Report the extra row count, total rows, and repeated IDs. "
                         "Recommend a review before removing anything.\n"
                         '{"rows": 6, "extra_rows": 2, "repeated_ids": ["A102", "A104"]}\n')
        self.assertEqual(self._state()["result"], REPORT)

    def test_unverified_last_instruction_completes_the_run(self) -> None:
        # Arrange
        self._await_report()

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "Completed: Explain the result (no verifier)\nDONE\n")

    def test_completed_run_does_not_repeat_the_last_step(self) -> None:
        # Arrange
        self._await_report()
        self.assertEqual(self._next().returncode, 0)

        # Act
        result = self._next()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "DONE\n")
