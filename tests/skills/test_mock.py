"""Exercise generated mocks in a copied skill with no editor or executables on PATH."""
import json
import subprocess
from typing import Final

from teddypath.runner import MockCase, MockReport

from .fixture import SkillRun, StandaloneSkill, folder_bytes


MARK: Final = "from pathlib import Path\nPath('ran').touch()\nprint('live')"


class MockTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.case = self.base / "Example case.json"

    def _write(self, case: MockCase) -> None:
        self.case.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")

    def _template(self, sut: SkillRun) -> MockCase:
        result = sut.command("mock", "--template", str(self.case))
        self.assertEqual(result.returncode, 0, result.stderr)
        case: MockCase = json.loads(self.case.read_bytes())
        return case

    def _report(self, result: subprocess.CompletedProcess[bytes], code: int = 0) -> MockReport:
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(result.stderr, b"")
        report: MockReport = json.loads(result.stdout)
        self.assertEqual(report["passed"], code == 0)
        return report

    def test_template_uses_bindings_and_a_route_that_exits_the_cycle(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"id": "ask", "instruction": "Review", "inputs": ["notes"], "output": "decision", "verify": MARK},
            {"script": MARK, "inputs": ["decision"], "routes": {"retry": "ask", "finish": "END"}},
        ]})
        before = folder_bytes(self.copy)

        # Act
        case = self._template(sut)

        # Assert
        self.assertEqual(case, {"inputs": {"notes": "Sample notes"}, "steps": {
            "ask": [{"answer": "Sample decision", "check": True}], "2": [{"stdout": "finish\n"}],
        }})
        self.assertEqual(folder_bytes(self.copy), before)
        self.assertFalse((self.base / "ran").exists())
        self.assertFalse((self.base / "TeddyPath").exists())

    def test_template_never_replaces_an_existing_file(self) -> None:
        # Arrange
        sut = self._copy(self.data)
        self.case.write_text("keep", encoding="utf-8")

        # Act
        result = sut.command("mock", "--template", str(self.case))

        # Assert
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.case.read_text(encoding="utf-8"), "keep")

    def test_mock_passes_values_through_checks_and_preserves_exact_terminal_stdout(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"script": MARK, "verify": MARK, "inputs": ["file"], "output": "notes"},
            {"instruction": "Decide", "verify": MARK, "inputs": ["notes"], "output": "decision"},
            {"script": MARK, "inputs": ["decision"], "routes": {"go": "publish", "drop": "END"}},
            {"id": "publish", "script": MARK},
        ]})
        self._write({"inputs": {"file": "A & B"}, "steps": {
            "1": [{"stdout": "  Café 🐻 \r\n", "check": True}],
            "2": [{"answer": "publish", "check": True}], "3": [{"stdout": " go \n"}],
            "publish": [{"stdout": "\nReport\t \r\n"}],
        }})
        before = folder_bytes(self.copy)

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["actual"]["path"], ["1", "2", "3", "publish"])
        self.assertEqual(report["actual"]["stdout"], "\nReport\t \r\n")
        self.assertEqual(report["trace"][0]["stdin"], "  Café 🐻 ")
        self.assertEqual(report["trace"][1]["inputs"], {"notes": "  Café 🐻 "})
        self.assertEqual(report["trace"][1]["stdin"], "publish")
        self.assertEqual(report["trace"][2]["inputs"], {"decision": "publish"})
        self.assertEqual(folder_bytes(self.copy), before)
        self.assertFalse((self.base / "ran").exists())
        self.assertFalse((self.base / "TeddyPath").exists())
        self.assertFalse(self.state.exists())

    def test_failure_retries_the_same_step_without_repeating_an_accepted_step(self) -> None:
        # Arrange
        sut = self._copy({"name": "Retry", "steps": [
            {"script": MARK, "output": "notes"}, {"script": MARK, "inputs": ["notes"], "verify": MARK},
        ]})
        self._write({"inputs": {}, "steps": {
            "1": [{"stdout": "ready\n"}],
            "2": [{"error": "Connection failed"}, {"stdout": "bad", "check": False},
                  {"stdout": "ok", "check": True}],
        }})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["actual"]["path"], ["1", "2", "2", "2"])
        self.assertEqual(report["actual"]["stdout"], "ok")
        self.assertNotIn("check", report["trace"][1])
        self.assertTrue(report["trace"][1]["retry"])
        self.assertEqual(report["trace"][2]["stdin"], "bad")
        self.assertEqual(report["trace"][3]["inputs"], {"notes": "ready"})
        self.assertFalse((self.base / "ran").exists())

    def test_failed_check_blocks_before_routing_and_hides_later_answers(self) -> None:
        # Arrange
        sut = self._copy({"name": "Rejected", "steps": [
            {"script": MARK, "verify": MARK, "routes": {"go": "next"}},
            {"id": "next", "instruction": "Continue", "output": "answer"},
        ]})
        self._write({"inputs": {}, "steps": {
            "1": [{"stdout": "unknown", "check": False}], "next": [{"answer": "hidden"}],
        }})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result, 1)
        self.assertEqual(report["actual"], {"path": ["1"], "stdout": None, "blocked": "check",
                                             "calls": [{"inputs": [], "stdin": "unknown"}]})
        self.assertNotIn(b"hidden", result.stdout)
        self.assertFalse((self.base / "ran").exists())

    def test_named_output_is_required_before_the_mock_check(self) -> None:
        # Arrange
        sut = self._copy({"name": "Empty", "steps": [{"script": MARK, "verify": MARK, "output": "summary"}]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "\n", "check": True}]}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result, 1)
        self.assertEqual(report["actual"]["blocked"], "output")
        self.assertNotIn("check", report["trace"][0])

    def test_unknown_route_can_be_an_expected_block(self) -> None:
        # Arrange
        sut = self._copy({"name": "Unknown", "steps": [{"script": MARK, "routes": {"go": "END"}}]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "other"}]},
                     "expect": {"path": ["1"], "stdout": None, "blocked": "route"}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertIn("Unknown result", report["trace"][0]["error"])
        self.assertFalse(report["trace"][0]["retry"])

    def test_changed_terminal_whitespace_fails_an_expectation(self) -> None:
        # Arrange
        sut = self._copy({"name": "Exact", "steps": [{"script": MARK}]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "done\n"}]},
                     "expect": {"path": ["1"], "stdout": "done", "blocked": None}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        self.assertEqual(self._report(result, 1)["actual"]["stdout"], "done\n")

    def test_changing_the_argument_order_fails_even_when_the_output_is_identical(self) -> None:
        # Arrange
        sut = self._copy({"name": "Call", "steps": [{"script": MARK, "inputs": ["right", "left"]}]})
        self._write({"inputs": {"left": "a", "right": "b"}, "steps": {"1": [{"stdout": "same"}]},
                     "expect": {"path": ["1"], "stdout": "same", "blocked": None,
                                "calls": [{"inputs": [["left", "a"], ["right", "b"]]}]}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        self.assertEqual(self._report(result, 1)["different_call"], 1)

    def test_fixed_passes_use_the_last_supplied_response_for_remaining_visits(self) -> None:
        # Arrange
        sut = self._copy({"name": "Passes", "steps": [
            {"script": MARK, "output": "number", "passes": 3}, {"instruction": "Read", "inputs": ["number"]},
        ]})
        self._write({"inputs": {}, "steps": {
            "1": [{"stdout": "first"}, {"stdout": "last\n"}], "2": [{"answer": ""}],
        }})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["actual"]["path"], ["1", "1", "1", "2"])
        self.assertEqual(report["trace"][-1]["inputs"], {"number": "last"})

    def test_model_answer_is_forwarded_as_the_next_instructions_previous_result(self) -> None:
        # Arrange
        sut = self._copy({"name": "Answers", "steps": ["Choose", "Report"]})
        self._write({"inputs": {}, "steps": {"1": [{"answer": "done"}], "2": [{"answer": ""}]}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        self.assertEqual(self._report(result)["trace"][1]["previous"], "done")

    def test_template_prompts_for_an_answer_needed_only_after_the_last_loop_pass(self) -> None:
        # Arrange
        sut = self._copy({"name": "Last handoff", "steps": [
            {"script": MARK}, {"instruction": "Review", "loop_from": 1, "passes": 2}, "Report",
        ]})
        case = self._template(sut)

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["trace"][1]["answer"], "")
        self.assertEqual(report["trace"][4]["previous"], case["steps"]["2"][0]["answer"])

    def test_back_route_takes_another_response_then_ends_with_exact_script_output(self) -> None:
        # Arrange
        sut = self._copy({"name": "Cycle", "steps": [
            {"id": "ask", "instruction": "Review", "output": "decision"},
            {"script": MARK, "inputs": ["decision"], "routes": {"retry": "ask", "go": "END"}},
        ]})
        self._write({"inputs": {}, "steps": {
            "ask": [{"answer": "change"}, {"answer": "accept"}], "2": [{"stdout": "retry"}, {"stdout": "go\n"}],
        }})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["actual"]["path"], ["ask", "2", "ask", "2"])
        self.assertEqual(report["actual"]["stdout"], "go\n")
        self.assertEqual(report["trace"][-1]["inputs"], {"decision": "accept"})

    def test_no_mock_can_change_the_behavior_of_a_normal_start(self) -> None:
        # Arrange
        sut = self._copy({"name": "Live", "steps": [{"script": MARK}]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "offline"}]}})
        self._report(sut.command("mock", str(self.case)))
        self.assertFalse((self.base / "ran").exists())

        # Act
        result = sut.start()

        # Assert
        self.assertEqual(self._stdout(result), "live\n")
        self.assertTrue((self.base / "ran").exists())
        self._progress(1)

    def test_mock_and_real_scripts_agree_on_checked_bindings_and_final_output(self) -> None:
        # Arrange
        sut = self._copy({"name": "Local", "steps": [
            {"script": "import sys\nsys.stdout.buffer.write(b'  go \\r\\n')",
             "verify": "import sys\nassert sys.stdin.read() == '  go '", "output": "decision",
             "routes": {"go": "report", "stop": "END"}},
            {"id": "report", "script": "import sys\nprint(sys.argv[1], end='!')", "inputs": ["decision"]},
        ]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "  go \r\n", "check": True}],
                                              "report": [{"stdout": "  go !"}]}})
        live = self._stdout(sut.start())
        values = self._progress(2)
        before = folder_bytes(self.run_dir)

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        report = self._report(result)
        self.assertEqual(report["actual"]["stdout"], live)
        self.assertEqual(report["trace"][1]["inputs"], values)
        self.assertEqual(folder_bytes(self.run_dir), before)

    def test_template_on_stdout_and_mock_replay_do_not_read_saved_paths_or_launch_shared_code(self) -> None:
        # Arrange
        sut = self._copy({"name": "Isolated", "steps": [{
            "script": "import shared.helper", "modules": {"helper": MARK}, "inputs": ["repo"],
        }]})
        self._stdout(sut.command("config", "repo=" + str(self.document)))
        before = folder_bytes(self.base / "TeddyPath")
        self.case.write_bytes(sut.command("mock", "--template").stdout)

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        self.assertEqual(self._report(result)["trace"][0]["inputs"], {"repo": "Sample repo"})
        self.assertEqual(folder_bytes(self.base / "TeddyPath"), before)
        self.assertFalse((self.base / "ran").exists())

    def test_missing_mock_check_is_rejected_without_falling_back_to_python(self) -> None:
        # Arrange
        sut = self._copy({"name": "Required", "steps": [{"script": MARK, "verify": MARK}]})
        self._write({"inputs": {}, "steps": {"1": [{"stdout": "answer"}]}})

        # Act
        result = sut.command("mock", str(self.case))

        # Assert
        self.assertIn("check", self._blocked(result))
        self.assertFalse((self.base / "ran").exists())
        self.assertFalse((self.base / "TeddyPath").exists())
