"""Run a copied skill with real local logic and explicit substitutes for its dependencies."""
import json
from typing import Final

from teddypath.runner import MockCase, MockReport, TestSuite

from .fixture import SkillRun, StandaloneSkill, folder_bytes


UNEXPECTED: Final = "raise SystemExit('This operation must stay mocked')"
DOUBLE: Final = "import sys\nprint(int(sys.argv[1]) * 2, end='')"
VALID: Final = """import sys
if sys.argv[1:] != ["21"] or sys.stdin.read() != "42":
    sys.exit("Wrong arguments or result")
"""
ATTEMPTS: Final = """import os
from pathlib import Path
marker: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "visited"
"""


class MixedTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.file = self.base / "offline tests.json"
        self.marker = self.base / "unexpected"
        self.touch = f"from pathlib import Path\nPath({str(self.marker)!r}).touch()\n"

    def _write(self, data: MockCase | TestSuite) -> None:
        self.file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _run(self, sut: SkillRun, *options: str, code: int = 0) -> MockReport:
        result = sut.command("mock", "--allow-real", str(self.file), *options)
        self.assertEqual(result.returncode, code, result.stderr)
        report: MockReport = json.loads(result.stdout)
        return report

    def _single(self, script: str) -> SkillRun:
        self._write({"inputs": {}, "steps": {"1": [{"script": "real"}]}})
        return self._copy({"name": "Real", "steps": [{"script": script}]})

    def test_file_alone_cannot_authorize_a_real_script(self) -> None:
        # Arrange
        sut = self._single(self.touch)

        # Act
        result = sut.command("mock", str(self.file))

        # Assert
        self.assertIn("--allow-real", self._blocked(result))
        self.assertFalse(self.marker.exists())

    def test_real_script_and_verifier_use_the_mocked_dependency_and_feed_the_model(self) -> None:
        # Arrange
        sut = self._copy({"name": "Mixed", "steps": [
            {"id": "request", "script": UNEXPECTED, "verify": UNEXPECTED, "output": "quantity"},
            {"id": "double", "script": DOUBLE, "verify": VALID, "inputs": ["quantity"], "output": "total"},
            {"id": "review", "instruction": "Review", "inputs": ["total"]},
        ]})
        self._write({"inputs": {}, "steps": {
            "request": [{"stdout": "21\r\n", "check": True}],
            "double": [{"script": "real", "check": "real"}], "review": [{"answer": ""}],
        }})
        before = folder_bytes(self.copy)

        # Act
        report = self._run(sut)

        # Assert
        self.assertTrue(report["passed"])
        self.assertNotIn("real_script", report["trace"][0])
        self.assertTrue(report["trace"][1]["real_script"])
        self.assertTrue(report["trace"][1]["real_check"])
        self.assertEqual(report["trace"][1]["stdin"], "42")
        self.assertEqual(report["trace"][2]["inputs"], {"total": "42"})
        self.assertEqual(before, folder_bytes(self.copy))
        self.assertFalse((self.base / "TeddyPath").exists())
        self.assertEqual(list(self.run_dir.iterdir()), [])

    def test_real_check_can_reject_mock_stdout_and_accept_a_retry(self) -> None:
        # Arrange
        sut = self._copy({"name": "Check", "steps": [{"script": UNEXPECTED, "verify": VALID, "inputs": ["q"]}]})
        self._write({"inputs": {"q": "21"}, "steps": {"1": [
            {"stdout": "bad", "check": "real"}, {"stdout": "42\r\n", "check": "real"},
        ]}})

        # Act
        report = self._run(sut)

        # Assert
        self.assertTrue(report["trace"][0]["retry"])
        self.assertIn("Wrong arguments", report["trace"][0]["error"])
        self.assertEqual(report["actual"]["stdout"], "42\r\n")

    def test_a_changed_intermediate_result_fails_even_without_a_consumer(self) -> None:
        # Arrange
        sut = self._copy({"name": "Different", "steps": [
            {"script": "print('unexpected', end='')"}, {"script": UNEXPECTED},
        ]})
        self._write({"inputs": {}, "steps": {"1": [{"script": "real"}], "2": [{"stdout": "end"}]},
                     "expect": {"path": ["1", "2"], "stdout": "end", "blocked": None,
                                "calls": [{"inputs": [], "stdout": "original"}, {"inputs": []}]}})

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertEqual(report["different_call"], 1)
        self.assertEqual(report["actual"]["calls"][0]["stdout"], "unexpected")

    def test_model_reply_can_be_verified_by_real_code(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"instruction": "Decide", "verify": VALID, "inputs": ["q"]}, "Hidden",
        ]})
        self._write({"inputs": {"q": "21"}, "steps": {
            "1": [{"answer": "wrong", "check": "real"}], "2": [{"answer": ""}],
        }})

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertEqual(report["actual"]["blocked"], "check")
        self.assertEqual(report["actual"]["path"], ["1"])
        self.assertTrue(report["trace"][0]["real_check"])

    def test_real_script_can_use_a_mocked_check_and_a_shared_module(self) -> None:
        # Arrange
        sut = self._copy({"name": "Module", "steps": [{
            "script": "from shared.maths import value\nprint(value, end='')",
            "modules": {"maths": "value: int = 42"}, "verify": UNEXPECTED,
        }]})
        self._write({"inputs": {}, "steps": {"1": [{"script": "real", "check": True}]}})

        # Act
        report = self._run(sut)

        # Assert
        self.assertEqual(report["actual"]["stdout"], "42")
        self.assertNotIn("real_check", report["trace"][0])

    def test_real_router_follows_checked_output_and_never_launches_a_skipped_script(self) -> None:
        # Arrange
        sut = self._copy({"name": "Route", "steps": [
            {"script": "print(' next ', end='')", "routes": {"next": "show", "else": "skip"}},
            {"id": "skip", "script": self.touch}, {"id": "show", "script": UNEXPECTED},
        ]})
        self._write({"inputs": {}, "steps": {
            "1": [{"script": "real"}], "skip": [{"script": "real"}], "show": [{"stdout": "received"}],
        }})

        # Act
        report = self._run(sut)

        # Assert
        self.assertEqual(report["actual"]["path"], ["1", "show"])
        self.assertEqual(report["actual"]["stdout"], "received")
        self.assertFalse(self.marker.exists())

    def test_missing_selected_check_is_caught_before_a_real_script_starts(self) -> None:
        # Arrange
        sut = self._copy({"name": "Missing", "steps": [{"script": self.touch, "verify": VALID}]})
        (self.copy / "scripts/check-1.py").unlink()
        self._write({"inputs": {}, "steps": {"1": [{"script": "real", "check": "real"}]}})

        # Act
        result = sut.command("mock", "--allow-real", str(self.file))

        # Assert
        self.assertIn("check-1.py", self._blocked(result))
        self.assertFalse(self.marker.exists())

    def test_real_execution_failure_skips_the_requested_check(self) -> None:
        # Arrange
        sut = self._copy({"name": "Blocked", "steps": [{"script": UNEXPECTED, "verify": self.touch}]})
        self._write({"inputs": {}, "steps": {"1": [{"script": "real", "check": "real"}]}})

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertEqual(report["actual"]["blocked"], "script")
        self.assertFalse(self.marker.exists())
        self.assertNotIn("check", report["trace"][0])

    def test_each_real_run_has_a_private_working_directory_and_script_state(self) -> None:
        # Arrange
        sut = self._single(ATTEMPTS + """
assert not marker.exists()
marker.touch()
Path("local").touch()
print(Path.cwd(), end="")
""")
        first = self._run(sut)

        # Act
        second = self._run(sut)

        # Assert
        self.assertNotEqual(first["actual"]["stdout"], second["actual"]["stdout"])
        self.assertFalse((self.base / "local").exists())
        self.assertEqual(list(self.base.glob("teddypath-test-*")), [])

    def test_real_retry_shares_state_with_its_previous_attempt(self) -> None:
        # Arrange
        sut = self._single(ATTEMPTS + """
if not marker.exists():
    marker.touch()
    raise SystemExit("Retry")
print("ok", end="")
""")
        self._write({"inputs": {}, "steps": {"1": [{"script": "real"}, {"script": "real"}]}})

        # Act
        report = self._run(sut)

        # Assert
        self.assertEqual(report["actual"]["path"], ["1", "1"])
        self.assertEqual(report["actual"]["stdout"], "ok")

    def test_offline_guard_prevents_socket_access_before_a_connection(self) -> None:
        # Arrange
        sut = self._single("import socket\nsocket.getaddrinfo('localhost', 0)")

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertIn("Network access is disabled", report["trace"][0]["error"])

    def test_child_process_guard_blocks_launches(self) -> None:
        # Arrange
        sut = self._single("import subprocess\nimport sys\nsubprocess.run([sys.executable, '--version'])")

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertIn("Child processes are disabled", report["trace"][0]["error"])

    def test_arbitrary_paths_in_json_never_select_a_program(self) -> None:
        # Arrange
        sut = self._single(self.touch)
        self.file.write_text('{"inputs":{},"steps":{"1":[{"script":"other.py"}]}}', encoding="utf-8")

        # Act
        result = sut.command("mock", "--allow-real", str(self.file))

        # Assert
        self.assertIn("expected mock fields", self._blocked(result))
        self.assertFalse(self.marker.exists())

    def test_per_step_timeout_applies_to_real_test_code(self) -> None:
        # Arrange
        sut = self._copy({"name": "Timeout", "steps": [{"script": "import time\ntime.sleep(30)", "timeout_seconds": 1}]})
        self._write({"inputs": {}, "steps": {"1": [{"script": "real"}]}})

        # Act
        report = self._run(sut, code=1)

        # Assert
        self.assertIn("timed out after 1 seconds", report["trace"][0]["error"])
        self.assertEqual(list(self.base.glob("teddypath-test-*")), [])
