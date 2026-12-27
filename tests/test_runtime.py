"""Exercise the copied helper with no editor, installed packages or PATH."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final
import unittest
from unittest.mock import patch


ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from teddypath.runner import Failure, SaveProgressRequest, SaveProgressUseCase, State


SCRIPT: Final = """\
[[steps]]
name = "Collect"
mode = "python"
execute = "scripts/collect.py"
"""
CHECK: Final = 'verify = "scripts/check.py"\n'
WRITE_BYTES: Final = 'import sys\nsys.stdout.buffer.write(b"\\xff\\x00\\r\\n")\n'
MARK: Final = 'from pathlib import Path\nPath("ran").touch()\n'
SESSION: Final = """\
import os
from pathlib import Path
marker = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "attempt"
"""


class CopiedRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Standalone skill ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.skill = self.root / "skill"
        self.scripts = self.skill / "scripts"
        self.scripts.mkdir(parents=True)
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        self.sut = self.scripts / "run.py"
        shutil.copyfile(ROOT / "teddypath" / "runner.py", self.sut)

    def _install(self, plan: str, script: str) -> None:
        (self.skill / "skill.toml").write_text(plan, encoding="utf-8")
        (self.scripts / "collect.py").write_text(script, encoding="utf-8")

    def _run(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(self.sut), *args],
            cwd=self.root,
            env=dict(os.environ, PATH="", LOCALAPPDATA=str(self.root)),
            capture_output=True,
            timeout=10,
        )

    def _start(self) -> subprocess.CompletedProcess[bytes]:
        return self._run("start", "--directory", str(self.run_dir))

    def test_redirected_instruction_uses_utf8_without_interpreter_flags(self) -> None:
        # Arrange
        self._install("""
[[steps]]
name = "Résumé"
mode = "model"
instruction = "Review 🍐 orders."
""", MARK)
        command = [sys.executable, "-S", "-B", str(self.sut), "start", "--directory", str(self.run_dir)]
        env = dict(os.environ, PYTHONIOENCODING="ascii", LOCALAPPDATA=str(self.root), PATH="")

        # Act
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, timeout=10)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        text = result.stdout.decode("utf-8")
        self.assertIn(f"Run directory: {self.run_dir}", text)
        self.assertIn("Review 🍐 orders.", text)
        self.assertEqual(result.stderr, b"")

    def _progress(self) -> dict[str, object]:
        progress: dict[str, object] = json.loads((self.run_dir / "state.json").read_bytes())
        return progress

    def test_verifier_state_survives_retry_in_the_same_run(self) -> None:
        # Arrange
        self._install(SCRIPT + CHECK, SESSION + 'print(marker.exists())\n')
        check = SESSION + """
import sys
if sys.stdin.read() == "False":
    marker.touch()
    sys.exit("retry")
"""
        (self.scripts / "check.py").write_text(check, encoding="utf-8")
        blocked = self._start()
        pending = self._progress()

        # Act
        result = self._run("next", str(self.run_dir))

        # Assert
        self.assertEqual(blocked.returncode, 1)
        self.assertIn(b"retry", blocked.stderr)
        self.assertEqual(pending["index"], 0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), b"True")
        self.assertEqual(self._progress()["index"], 1)

    def test_start_rejects_leftover_script_state_without_a_checkpoint(self) -> None:
        # Arrange
        self._install(SCRIPT, MARK)
        (self.run_dir / "script-state").mkdir()

        # Act
        result = self._start()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"fresh run directory", result.stderr)
        self.assertFalse((self.run_dir / "state.json").exists())
        self.assertFalse((self.root / "ran").exists())

    def test_separate_runs_have_independent_script_files(self) -> None:
        # Arrange
        self._install(SCRIPT, SESSION + 'print(marker.exists())\nmarker.touch()\n')
        first = self._start()
        other = self.root / "other"
        other.mkdir()

        # Act
        result = self._run("start", "--directory", str(other))

        # Assert
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), b"False")
        self.assertTrue((self.run_dir / "script-state" / "attempt").is_file())
        self.assertTrue((other / "script-state" / "attempt").is_file())

    def test_terminal_script_without_a_text_consumer_preserves_binary_stdout(self) -> None:
        # Arrange
        self._install(SCRIPT, WRITE_BYTES)

        # Act
        result = self._start()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"\xff\x00\r\n")
        self.assertEqual(self._progress()["index"], 1)

    def test_invalid_text_stops_before_the_verifier(self) -> None:
        # Arrange
        self._install(SCRIPT + CHECK, WRITE_BYTES)
        (self.scripts / "check.py").write_text(MARK, encoding="utf-8")

        # Act
        result = self._start()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"BLOCKED: Collect", result.stderr)
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(self._progress()["index"], 0)

    def test_missing_verifier_prevents_script_side_effects(self) -> None:
        # Arrange
        self._install(SCRIPT + CHECK, MARK)

        # Act
        result = self._start()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"scripts/check.py", result.stderr)
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(self._progress()["index"], 0)

    def test_incomplete_model_input_keeps_the_instruction_hidden(self) -> None:
        # Arrange
        self._install("""
[[steps]]
name = "Review"
mode = "model"
inputs = ["summary"]
instruction = "Check the prepared report."
""", MARK)

        # Act
        result = self._start()

        # Assert
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"Missing input: summary", result.stderr)
        self.assertEqual(self._progress()["index"], 0)

    def test_retry_uses_the_saved_output_without_repeating_a_successful_script(self) -> None:
        # Arrange
        self._install(SCRIPT + """
output = "answer"
[[steps]]
name = "Report"
mode = "python"
inputs = ["answer"]
execute = "scripts/report.py"
""", 'print("saved")\n')
        self.assertEqual(self._start().returncode, 1)
        (self.scripts / "collect.py").unlink()
        (self.scripts / "report.py").write_text("import sys\nprint(sys.argv[1], end='')", encoding="utf-8")

        # Act
        result = self._run("next", str(self.run_dir))

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"saved")
        self.assertEqual(self._progress()["index"], 2)


class SaveProgressTests(unittest.TestCase):
    def test_failed_checkpoint_replacement_preserves_prior_progress(self) -> None:
        # Arrange
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        file = Path(temp.name) / "state.json"
        state: State = {"plan": "test", "index": 1, "values": {"input": "first"}}
        original = json.dumps(state)
        file.write_text(original, encoding="utf-8")
        request = SaveProgressRequest(file, state, "output", "second")
        sut = SaveProgressUseCase()

        # Act
        with patch.object(Path, "replace", side_effect=OSError("Disk full")):
            result = sut.Execute(request)

        # Assert
        self.assertEqual(result, Failure("Could not save progress: Disk full"))
        self.assertEqual(file.read_text(encoding="utf-8"), original)
        self.assertEqual(state["index"], 1)
        self.assertEqual(state["values"], {"input": "first"})
