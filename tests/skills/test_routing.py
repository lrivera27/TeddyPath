import json
import os
import subprocess
import sys
import time

from teddypath.runner import State

from .fixture import SkillLibrary, SkillRun, StandaloneSkill


def _review() -> dict[str, object]:
    return {"name": "Review", "steps": [
        {"id": "review", "script": "import sys\nprint(sys.argv[1])", "inputs": ["decision"],
         "routes": {"change": "revise", "go": "accept", "drop": "END"}},
        {"id": "revise", "instruction": "Revise", "output": "notes", "next_step": "accept"},
        {"id": "accept", "instruction": "Accept"},
    ]}


class ReviewAnswerTests(StandaloneSkill):
    def _start_review(self, check: str | None = None) -> SkillRun:
        question: dict[str, object] = {
            "id": "ask", "instruction": "Ask for change, drop or go.", "output": "decision",
        }
        if check is not None:
            question["verify"] = check
        sut = self._copy({"name": "Review", "steps": [
            question,
            {"script": "import sys\nprint(sys.argv[1].strip().lower())", "inputs": ["decision"],
             "routes": {"change": "revise", "drop": "END", "go": "implement"}},
            {"id": "revise", "instruction": "Revise the plan.", "next_step": "ask"},
            {"id": "implement", "instruction": "Implement the approved plan."},
        ]})
        self._stdout(sut.start())
        return sut

    def test_unknown_result_accepts_a_corrected_model_answer_in_the_same_run(self) -> None:
        # Arrange
        sut = self._start_review()
        blocked = self._blocked(sut.next("decision=looks good"))

        # Act
        result = sut.next("decision=GO")

        # Assert
        self.assertIn("Implement the approved plan.", self._stdout(result))
        self.assertIn("decision=<value>", blocked)
        self.assertEqual(self._progress(3)["decision"], "GO")

    def test_corrected_answer_must_pass_the_question_check(self) -> None:
        # Arrange
        sut = self._start_review("import sys\nif sys.stdin.read().strip() == 'go': sys.exit('Check failed')")
        self._blocked(sut.next("decision=looks good"))

        # Act
        result = sut.next("decision=go")

        # Assert
        self.assertIn("Check failed", self._blocked(result))
        self.assertEqual(self._progress(1)["decision"], "looks good")

    def test_checkpoint_from_before_the_fix_can_recover(self) -> None:
        # Arrange
        sut = self._start_review()
        self._blocked(sut.next("decision=looks good"))
        saved: State = json.loads(self.state.read_bytes())
        saved.pop("previous", None)
        self.state.write_text(json.dumps(saved), encoding="utf-8")

        # Act
        result = sut.next("decision=change")

        # Assert
        self.assertIn("Revise the plan.", self._stdout(result))
        self.assertEqual(self._progress(2)["decision"], "change")

    def test_accepted_decision_is_locked_after_routing(self) -> None:
        # Arrange
        sut = self._start_review()
        self._stdout(sut.next("decision=go"))

        # Act
        result = sut.next("decision=drop")

        # Assert
        self.assertIn("earlier input", self._blocked(result))
        self.assertEqual(self._progress(3)["decision"], "go")


class RouteTests(StandaloneSkill):
    def test_skip_and_resume_without_a_skipped_output(self) -> None:
        # Arrange
        sut = self._copy(_review())
        first = self._stdout(sut.start("decision=go"))

        # Act
        final = self._stdout(sut.next())

        # Assert
        self.assertIn("Accept", first)
        self.assertNotIn("Revise", first)
        self.assertEqual(final.strip(), "DONE")
        self.assertNotIn("notes", self._progress(3))

    def test_unknown_route_keeps_input_editable_on_retry(self) -> None:
        # Arrange
        sut = self._copy(_review())
        error = self._blocked(sut.start("decision=unknown"))

        # Act
        retried = sut.next("decision=change")

        # Assert
        self.assertIn("Unknown result", error)
        self.assertIn("Revise", self._stdout(retried))
        self._progress(1)

    def test_backward_route_repeats_until_script_selects_exit(self) -> None:
        # Arrange
        script = """import os
from pathlib import Path
flag: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "flag"
print("go" if flag.exists() else "change")
flag.touch()
"""
        sut = self._copy({"name": "Cycle", "steps": [
            {"id": "review", "script": script, "routes": {"change": "edit", "go": "done"}},
            {"id": "edit", "instruction": "Revise", "next_step": "review"},
            {"id": "done", "script": "print('accepted', end='')"},
        ]})
        first = self._stdout(sut.start())

        # Act
        result = sut.next()

        # Assert
        self.assertIn("Revise", first)
        self.assertEqual(self._stdout(result), "accepted")
        self._progress(3)

    def test_early_exit_preserves_exact_stdout(self) -> None:
        # Arrange
        sut = self._copy(_review())

        # Act
        result = sut.start("decision=drop")

        # Assert
        self.assertEqual(self._stdout(result), "drop\n")
        self._progress(3)

    def test_script_and_verifier_import_shared_files_in_a_copy(self) -> None:
        # Arrange
        sut = self._copy({"name": "Helpers", "steps": [{
            "modules": {"git": "from shared import constants\nvalue: int = constants.number",
                        "constants": "number: int = 42"},
            "script": "from shared.git import value\nprint(value)",
            "verify": "import shared.git\nimport sys\nassert int(sys.stdin.read()) == shared.git.value",
        }]})

        # Act
        result = sut.start()

        # Assert
        self.assertEqual(self._stdout(result), "42\n")
        self._progress(1)

    def test_wording_change_keeps_checkpoint(self) -> None:
        # Arrange
        sut = self._copy({"name": "Edit", "steps": ["Review", "Old wording"]})
        self._stdout(sut.start())
        file = self.copy / "skill.toml"
        file.write_text(file.read_text(encoding="utf-8").replace("Old wording", "New wording"), encoding="utf-8")

        # Act
        result = sut.next("@result=ready")

        # Assert
        self.assertIn("New wording", self._stdout(result))
        self._progress(1)

    def test_changed_routes_invalidate_checkpoint(self) -> None:
        # Arrange
        sut = self._copy(_review())
        self._stdout(sut.start("decision=go"))
        file = self.copy / "skill.toml"
        file.write_text(file.read_text(encoding="utf-8").replace('"go" = "accept"', '"go" = "END"'), encoding="utf-8")

        # Act
        result = sut.next()

        # Assert
        self.assertIn("different plan", self._blocked(result))
        self._progress(2)


class RoutingPlanTests(SkillLibrary):
    def test_preview_follows_selected_result(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", dict(_review(), preview=True))
        first = sut.change("start", saved)

        # Act
        next_step = sut.change("complete", dict(first, result="go"))

        # Assert
        self.assertEqual(next_step["card"], 3)

    def test_bypassed_producer_is_rejected(self) -> None:
        # Arrange
        sut = self.library
        steps = [{"script": "print('skip')", "routes": {"skip": "end", "run": "middle"}},
                 {"id": "middle", "instruction": "Read", "output": "notes"},
                 {"id": "end", "instruction": "Report", "inputs": ["notes"]}]

        # Act
        with self.assertRaises(ValueError) as error:
            sut.change("create", {"name": "Bypass", "steps": steps})

        # Assert
        self.assertIn("produced before", str(error.exception))

    def test_branch_with_no_exit_is_rejected(self) -> None:
        # Arrange
        sut = self.library
        steps = [{"script": "print('go')", "routes": {"go": "END", "retry": "stuck"}},
                 {"id": "stuck", "instruction": "Revise", "next_step": "stuck"}]

        # Act
        with self.assertRaises(ValueError) as error:
            sut.change("create", {"name": "Dead end", "steps": steps})

        # Assert
        self.assertIn("cannot reach the end", str(error.exception))

    def test_unknown_destination_is_rejected(self) -> None:
        # Arrange
        sut = self.library
        steps = [{"script": "print('go')", "routes": {"go": "missing"}}]

        # Act
        with self.assertRaises(ValueError) as error:
            sut.change("create", {"name": "Missing", "steps": steps})

        # Assert
        self.assertIn("Unknown step ID", str(error.exception))

    def test_helper_imports_are_validated_before_publication(self) -> None:
        # Arrange
        sut = self.library
        step = {"script": "import shared.git", "modules": {"git": "import shared.missing"}}

        # Act
        with self.assertRaises(ValueError) as error:
            sut.change("create", {"name": "Missing", "steps": [step]})

        # Assert
        self.assertIn("shared.missing", str(error.exception))
        self.assertEqual(list(self.folder.iterdir()), [])


class RunControlsTests(StandaloneSkill):
    def test_verifier_timeout_keeps_step_pending(self) -> None:
        # Arrange
        step = {"script": "print(1)", "verify": "import time\ntime.sleep(30)", "timeout_seconds": 1}
        sut = self._copy({"name": "Slow", "steps": [step]})

        # Act
        result = sut.start()

        # Assert
        self.assertIn("check-1.py timed out", self._blocked(result))
        self._progress(0)

    def test_history_omits_inputs_and_results(self) -> None:
        # Arrange
        sut = self._copy(_review())
        self._stdout(sut.start("decision=go"))

        # Act
        history = self._stdout(sut.command("history"))

        # Assert
        self.assertNotIn("decision", history)
        self.assertEqual(json.loads(history)[0]["pending_step"], 3)

    def test_cleanup_leaves_unrelated_files_intact(self) -> None:
        # Arrange
        sut = self._copy(_review())
        keep = self.run_dir / "keep"
        keep.touch()
        self._stdout(sut.start("decision=drop"))

        # Act
        self._stdout(sut.command("clean", str(self.run_dir), "--yes"))

        # Assert
        self.assertTrue(keep.exists())
        self.assertFalse(self.state.exists())
        self.assertFalse((self.run_dir / "script-state").exists())
        self.assertEqual(json.loads(self._stdout(sut.command("history"))), [])

    def test_cleanup_rejects_replaced_checkpoint(self) -> None:
        # Arrange
        sut = self._copy(_review())
        self._stdout(sut.start("decision=drop"))
        self.state.write_text("{}", encoding="utf-8")

        # Act
        result = sut.command("clean", str(self.run_dir), "--yes")

        # Assert
        self.assertIn("no longer matches", self._blocked(result))
        self.assertTrue(self.state.exists())
        self.assertTrue((self.run_dir / "script-state").exists())

    def test_cleanup_requires_confirmation(self) -> None:
        # Arrange
        sut = self._copy(_review())
        self._stdout(sut.start("decision=drop"))

        # Act
        result = sut.command("clean", str(self.run_dir))

        # Assert
        self.assertIn("--yes", self._blocked(result))
        self._progress(3)

    def test_cancel_preserves_checkpoint_for_retry(self) -> None:
        # Arrange
        sut = self._copy({"name": "Cancel", "steps": [{"script": """import os
import time
from pathlib import Path
marker: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "started"
if not marker.exists():
    marker.touch()
    time.sleep(20)
print("done")
"""}]})
        process = self._begin(sut, "start", "--directory", str(self.run_dir))

        # Act
        error = self._cancel(sut, process)

        # Assert
        self.assertIn(b"cancelled", error)
        self._progress(0)
        self.assertEqual(self._stdout(sut.next()), "done\n")

    def test_cancel_during_a_long_handoff_keeps_the_result_for_retry(self) -> None:
        # Arrange
        sut = self._copy({"name": "Long retry", "steps": [
            {"script": "print('x' * 150000)", "output": "text"},
            {"inputs": ["text"], "script": """import os
import sys
import time
from pathlib import Path
marker: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "started"
if not marker.exists():
    marker.touch()
    time.sleep(20)
print(len(sys.argv[1]))
"""},
        ]})
        process = self._begin(sut, "start", "--directory", str(self.run_dir))

        # Act
        error = self._cancel(sut, process)

        # Assert
        self.assertIn(b"cancelled", error)
        self.assertNotIn(b"x" * 100, error)
        self.assertEqual(len(self._progress(1)["text"]), 150000)
        self.assertEqual(self._stdout(sut.next()), "150000\n")

    def test_cancelling_a_tool_leaves_the_instruction_open(self) -> None:
        # Arrange
        source = """import os
from pathlib import Path
import time

marker: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "started"
marker.touch()
time.sleep(20)
"""
        tool = {"name": "lookup", "description": "Check a build.", "script": source}
        sut = self._copy({"name": "Check", "steps": [{"instruction": "Review", "tools": [tool]}]})
        self._stdout(sut.start())
        before = self.state.read_bytes()
        process = self._begin(sut, "tool", str(self.run_dir), "lookup")

        # Act
        error = self._cancel(sut, process)

        # Assert
        self.assertIn(b"cancelled", error)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(self._stdout(sut.next()), "DONE\n")

    def _cancel(self, sut: SkillRun, process: subprocess.Popen[bytes]) -> bytes:
        self._stdout(sut.command("cancel", str(self.run_dir)))
        _, error = process.communicate(timeout=5)
        return error

    def _begin(self, sut: SkillRun, *arguments: str) -> subprocess.Popen[bytes]:
        script = sut.skill / "scripts/run.py"
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", "-B", str(script), *arguments],
            env=dict(os.environ, LOCALAPPDATA=str(self.base)), cwd=self.base, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        marker = self.run_dir / "script-state" / "started"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(marker.exists())
        return process
