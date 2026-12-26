import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final
import unittest


EXAMPLES: Final = Path(__file__).resolve().parents[1] / "examples"
SAMPLE: Final = EXAMPLES / "demo" / "orders.csv"


class RunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory(prefix="Runner copy ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.skill = shutil.copytree(EXAMPLES / "duplicate-check", self.root / "skill")
        self.steps = self.skill / "steps"
        self.file = self.root / "state.json"
        self._command("start", "--directory", str(self.root))

    def _command(self, *arguments: str, blocked: bool = False) -> str:
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(self.skill / "runner.py"), *arguments],
            cwd=self.root, capture_output=True, text=True, encoding="utf-8", timeout=10,
        )
        if blocked:
            self.assertNotEqual(process.returncode, 0)
            self.assertTrue(process.stderr.startswith("BLOCKED:"), process.stderr)
            return process.stderr

        self.assertEqual(process.returncode, 0, process.stderr)
        return process.stdout

    def _state(self) -> dict[str, object]:
        state: dict[str, object] = json.loads(self.file.read_text(encoding="utf-8"))
        return state

    def test_required_input_precedes_verification(self) -> None:
        (self.steps / "check_input.py").unlink()
        missing = self._command("next", str(self.root), blocked=True)
        self.assertIn("No CSV supplied", missing)
        configured = self._command("next", str(self.root), str(SAMPLE), blocked=True)
        self.assertIn("check_input.py", configured)
        self.assertEqual(self._state(), {"index": 0})

    def test_missing_python_operation_leaves_step_pending(self) -> None:
        config = self.skill / "skill.toml"
        original = config.read_text(encoding="utf-8")
        config.write_text(original.replace('execute = "steps/count.py"', ""), encoding="utf-8")

        error = self._command("next", str(self.root), str(SAMPLE), blocked=True)
        self.assertIn("execute", error)
        self.assertEqual(self._state(), {"index": 1, "csv": str(SAMPLE)})

    def test_execution_failure_skips_verifier_and_retries_python_step(self) -> None:
        count = self.steps / "count.py"
        verifier = self.steps / "check_result.py"
        count.write_text('import sys\nsys.exit("Counting failed")\n', encoding="utf-8")
        verifier.write_text('from pathlib import Path\nPath("verified").touch()\n', encoding="utf-8")

        error = self._command("next", str(self.root), str(SAMPLE), blocked=True)
        self.assertIn("Counting failed", error)
        self.assertFalse((self.root / "verified").exists())
        self.assertEqual(self._state(), {"index": 1, "csv": str(SAMPLE)})

        shutil.copyfile(EXAMPLES / "duplicate-check" / "steps" / "count.py", count)
        output = self._command("next", str(self.root))
        self.assertTrue((self.root / "verified").exists())
        self.assertIn("Explain the result", output)
        self.assertEqual(self._state()["index"], 2)

    def test_failed_verification_discards_report_until_retry(self) -> None:
        verifier = self.steps / "check_result.py"
        verifier.write_text('import sys\nsys.exit("Report rejected")\n', encoding="utf-8")
        error = self._command("next", str(self.root), str(SAMPLE), blocked=True)
        self.assertIn("Report rejected", error)
        self.assertEqual(self._state(), {"index": 1, "csv": str(SAMPLE)})

        shutil.copyfile(EXAMPLES / "duplicate-check" / "steps" / "check_result.py", verifier)
        self._command("next", str(self.root))
        self.assertEqual(self._state()["result"], {"rows": 6, "extra_rows": 2, "repeated_ids": ["A102", "A104"]})
        finish = self._command("next", str(self.root))
        self.assertIn("(no verifier)", finish)
        self.assertTrue(finish.endswith("DONE\n"))
        self.assertEqual(self._command("next", str(self.root)), "DONE\n")
