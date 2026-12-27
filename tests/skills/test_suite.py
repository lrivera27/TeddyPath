"""Named cases are independent even when one fails or creates script state."""
import json
from typing import Final

from teddypath.runner import MockCase, SuiteReport, TestSuite

from .fixture import SkillRun, StandaloneSkill


ONCE: Final = """import os
from pathlib import Path
state: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "seen"
if state.exists():
    raise SystemExit("Test data leaked")
state.touch()
print("fresh", end="")
"""


def _real(expected: str) -> MockCase:
    return {"inputs": {}, "steps": {"1": [{"script": "real"}]},
            "expect": {"path": ["1"], "blocked": None, "stdout": expected}}


class SuiteTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.file = self.base / "Sample suite.json"
        self.first: MockCase = {"inputs": {}, "steps": {"1": [{"stdout": "mocked"}]}}

    def _write(self, suite: TestSuite) -> None:
        self.file.write_text(json.dumps(suite, ensure_ascii=False), encoding="utf-8")

    def _run(self, sut: SkillRun, *options: str, code: int = 0) -> SuiteReport:
        result = sut.command("mock", str(self.file), *options)
        self.assertEqual(result.returncode, code, result.stderr)
        report: SuiteReport = json.loads(result.stdout)
        return report

    def test_suite_continues_after_a_mismatch_with_fresh_state_and_an_ordered_summary(self) -> None:
        # Arrange
        sut = self._copy({"name": "Suite", "steps": [{"script": ONCE}]})
        self._write({"tests": [
            {"name": "Sample", "case": self.first},
            {"name": "Fails", "case": _real("wrong")},
            {"name": "New state", "case": _real("fresh")},
        ]})

        # Act
        report = self._run(sut, "--allow-real", code=1)

        # Assert
        self.assertFalse(report["passed"])
        self.assertEqual((report["passed_count"], report["failed_count"]), (2, 1))
        self.assertEqual(report["tests"][0]["name"], "Sample")
        self.assertFalse(report["tests"][1]["result"]["passed"])
        self.assertEqual(report["tests"][2]["name"], "New state")
        self.assertTrue(report["tests"][2]["result"]["passed"])
        self.assertFalse((self.base / "TeddyPath").exists())

    def test_selecting_a_mocked_case_does_not_authorize_real_siblings(self) -> None:
        # Arrange
        sut = self._copy({"name": "Suite", "steps": [{"script": ONCE}]})
        self._write({"tests": [{"name": "Real", "case": _real("fresh")}, {"name": "Café", "case": self.first}]})

        # Act
        report = self._run(sut, "--test", "CAFÉ")

        # Assert
        self.assertTrue(report["passed"])
        self.assertEqual(len(report["tests"]), 1)
        self.assertEqual(report["tests"][0]["name"], "Café")

    def test_bad_second_case_prevents_any_real_script_from_starting(self) -> None:
        # Arrange
        marker = self.base / "ran"
        script = f"from pathlib import Path\nPath({str(marker)!r}).touch()"
        sut = self._copy({"name": "Suite", "steps": [{"script": script}]})
        self._write({"tests": [{"name": "Real", "case": _real("fresh")},
                               {"name": "Outdated", "case": {"inputs": {}, "steps": {}}}]})

        # Act
        result = sut.command("mock", "--allow-real", str(self.file))

        # Assert
        self.assertIn("Outdated", self._blocked(result))
        self.assertFalse(marker.exists())

    def test_missing_real_file_fails_only_its_case_without_falling_back_to_a_mock(self) -> None:
        # Arrange
        sut = self._copy({"name": "Missing", "steps": [{"brief": "Calculate the total."}]})
        self._write({"tests": [{"name": "Real", "case": _real("fresh")}, {"name": "Mock", "case": self.first}]})

        # Act
        report = self._run(sut, "--allow-real", code=1)

        # Assert
        self.assertIn("step-1.py", str(report["tests"][0]["result"].get("error")))
        self.assertTrue(report["tests"][1]["result"]["passed"])

    def test_duplicate_names_cannot_hide_a_case(self) -> None:
        # Arrange
        sut = self._copy({"name": "Names", "steps": [{"script": ONCE}]})
        self._write({"tests": [{"name": "Case", "case": self.first}, {"name": " case ", "case": self.first}]})

        # Act
        result = sut.command("mock", str(self.file))

        # Assert
        self.assertIn("Duplicate test name", self._blocked(result))

    def test_suite_with_any_real_operation_requires_explicit_permission(self) -> None:
        # Arrange
        sut = self._copy({"name": "Suite", "steps": [{"script": ONCE}]})
        self._write({"tests": [{"name": "Sample", "case": self.first}, {"name": "Run", "case": _real("fresh")}]})

        # Act
        result = sut.command("mock", str(self.file))

        # Assert
        self.assertIn("--allow-real", self._blocked(result))
        self.assertEqual(result.stdout, b"")
