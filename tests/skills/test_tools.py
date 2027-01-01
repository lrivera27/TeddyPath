"""Instruction tools in a copied skill, with no editor or executables on PATH."""
import json
import subprocess
from typing import Final

from teddypath.runner import State
from teddypath.skills.definition import ToolFields

from .fixture import SkillRun, StandaloneSkill, folder_bytes


MARK: Final = "from pathlib import Path\nPath('unexpected').touch()\n"
ECHO: Final = "import sys\nprint('|'.join(sys.argv[1:]), end='')\n"
STATE: Final = """\
from pathlib import Path
import os

log: Path = Path(os.environ["TEDDYPATH_STATE_DIR"]) / "log.txt"
"""


def _tool(name: str = "details", script: str = ECHO, *, arguments: tuple[str, ...] = (),
          inputs: tuple[str, ...] = ()) -> ToolFields:
    return {"name": name, "description": f"Ask for {name}.", "script": script,
            "arguments": list(arguments), "inputs": list(inputs)}


class ToolTests(StandaloneSkill):
    def _start(self, *tools: ToolFields, **settings: object) -> SkillRun:
        instruction = {"instruction": "Inspect builds.", "tools": list(tools), **settings}
        sut = self._copy({"name": "Builds", "steps": [instruction]})
        self._stdout(sut.start())
        return sut

    def _error(self, result: subprocess.CompletedProcess[bytes]) -> str:
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr.startswith(b"TOOL ERROR:"), result.stderr)
        return result.stderr.decode("utf-8")

    def test_resaving_an_ordinary_skill_can_resume_a_checkpoint_from_before_tools(self) -> None:
        # Arrange
        sut = self._copy({"name": "Legacy review", "steps": [
            {"instruction": "Answer the question.", "output": "result"},
            {"instruction": "Check this response.", "inputs": ["result"]},
        ]})
        # This plan identity came from the runner before tool support, at 8b95cdd
        checkpoint: State = {"plan": "f77de573d6c9025c133615f336fbde77a466bfe176bfec49027ba7474866d3b0",
                             "index": 0, "values": {}, "total": 2}
        self.state.write_text(json.dumps(checkpoint), encoding="utf-8")

        # Act
        prompt = self._stdout(sut.next("result=ready"))

        # Assert
        self.assertIn("Check this response.", prompt)
        self.assertIn('result = "ready"', prompt)
        self.assertNotIn("Optional tools", prompt)
        self.assertNotIn("tools", (self.copy / "skill.toml").read_text(encoding="utf-8"))

    def test_start_reveals_only_the_current_tool_commands_without_calling_them(self) -> None:
        # Arrange
        sut = self._copy({"name": "Builds", "steps": [
            {"script": "print('Running 842')"},
            {"instruction": "Inspect", "tools": [_tool(script=MARK, arguments=("build_id",)), _tool("refresh")]},
            {"instruction": "Publish", "tools": [_tool("release")]},
        ]})
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")

        # Act
        prompt = self._stdout(sut.start())

        # Assert
        self.assertIn("INPUTS\nPrevious result:\n  Running 842", prompt)
        self.assertIn("TOOLS\n  details(build_id) — Ask for details.", prompt)
        self.assertIn("Ask for refresh.", prompt)
        self.assertTrue(prompt.endswith("NEXT\n  next\n"))
        self.assertEqual(prompt.count(str(self.run_dir)), 1)
        self.assertNotIn("scripts/run.py", prompt)
        self.assertNotIn("release", prompt)
        self.assertNotIn("unexpected", prompt)
        self.assertNotIn("details", entry)
        self.assertIn('tool "RUN" name "arg=value"', entry)
        self.assertIn('next "RUN"', entry)
        self.assertFalse((self.base / "unexpected").exists())

    def test_arguments_follow_selected_inputs_in_declared_order_without_changing_progress(self) -> None:
        # Arrange
        tool = _tool(arguments=("build_id", "query"), inputs=("project",))
        sut = self._copy({"name": "Builds", "steps": [
            {"instruction": "Inspect", "tools": [tool], "inputs": ["other", "project"], "output": "report"},
        ]})
        self._stdout(sut.start("project=Café & notes", "other=not for the tool"))
        before = self.state.read_bytes()

        # Act
        result = sut.tool("details", "query=job=🍐 & dir", "build_id=842")

        # Assert
        self.assertEqual(self._stdout(result), "Café & notes|842|job=🍐 & dir")
        self.assertEqual(self.state.read_bytes(), before)

    def test_a_tool_can_repeat_and_share_run_files_with_scripts_without_repeating_setup(self) -> None:
        # Arrange
        setup = STATE + 'log.write_text("ready", encoding="utf-8")'
        append = STATE + """
from shared.labels import suffix
log.write_text(log.read_text(encoding="utf-8") + suffix, encoding="utf-8")
"""
        finish = STATE + 'print(log.read_text(encoding="utf-8"), end="")'
        sut = self._copy({"name": "Builds", "steps": [
            {"script": setup, "modules": {"labels": 'suffix: str = "!"'}},
            {"instruction": "Inspect", "tools": [_tool(script=append)]},
            {"script": finish},
        ]})
        self._stdout(sut.start())
        before = folder_bytes(self.copy)
        self._stdout(sut.tool("details"))
        self._stdout(sut.tool("details"))

        # Act
        result = sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "ready!!")
        self.assertEqual(folder_bytes(self.copy), before)

    def test_next_can_skip_all_tools_even_if_an_optional_file_is_missing(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK))
        (self.copy / "scripts/tool-1-details.py").unlink()

        # Act
        result = sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")
        self.assertFalse((self.base / "unexpected").exists())

    def test_tool_calls_leave_answer_verification_to_next_even_after_a_failed_check(self) -> None:
        # Arrange
        check = "import sys\nif sys.stdin.read() != 'ok': sys.exit('Answer rejected')"
        sut = self._start(_tool(script="print('independent')"), verify=check)
        rejected = self._blocked(sut.next("@result=wrong"))

        # Act
        result = sut.tool("details")

        # Assert
        self.assertIn("Answer rejected", rejected)
        self.assertEqual(self._stdout(result), "independent\n")
        self.assertEqual(self._progress(0), {})
        self.assertEqual(self._stdout(sut.next("@result=ok")), "DONE\n")

    def test_tool_error_can_be_retried_without_replacing_the_answer(self) -> None:
        # Arrange
        lookup = "import sys\nif sys.argv[1] == '0': sys.exit('Build unavailable')\nprint('ready')"
        sut = self._start(_tool(script=lookup, arguments=("id",)), output="answer")
        failure = self._error(sut.tool("details", "id=0"))

        # Act
        result = sut.tool("details", "id=1")

        # Assert
        self.assertIn("Build unavailable", failure)
        self.assertEqual(self._stdout(result), "ready\n")
        self.assertEqual(self._progress(0), {})
        self.assertEqual(self._stdout(sut.next("answer=reviewed")), "DONE\n")
        self.assertEqual(self._progress(1), {"answer": "reviewed"})

    def test_rejected_arguments_never_run_python(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK, arguments=("id",)))

        # Act
        self._reject_arguments(sut)

        # Assert
        self.assertFalse((self.base / "unexpected").exists())

    def test_tool_call_cannot_override_a_bound_instruction_input(self) -> None:
        # Arrange
        tool = _tool(script=MARK, inputs=("project",))
        sut = self._copy({"name": "Inspect", "steps": [
            {"instruction": "Review", "inputs": ["project"], "tools": [tool]},
        ]})
        self._stdout(sut.start("project=original"))

        # Act
        result = sut.tool("details", "project=replacement")

        # Assert
        self.assertIn("Expected: none", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())
        self.assertEqual(self._progress(0), {"project": "original"})

    def _reject_arguments(self, sut: SkillRun) -> None:
        for pairs, expected in (
            ((), "Missing tool arguments: id"),
            (("id=1", "unexpected=2"), "Expected: id"),
            (("id=1", "id=2"), "Expected: id"),
            (("id= ",), "Expected: id"),
        ):
            with self.subTest(pairs=pairs):
                self.assertIn(expected, self._error(sut.tool("details", *pairs)))

    def _two_cards(self) -> SkillRun:
        return self._copy({"name": "Builds", "steps": [
            {"instruction": "Read", "tools": [_tool("first", MARK)], "output": "summary"},
            {"instruction": "Check", "tools": [_tool("second", MARK)]},
        ]})

    def _open_cards(self) -> SkillRun:
        return self._copy({"name": "Explore", "steps": [
            {"instruction": "Investigate", "tools": [_tool("lookup", MARK)]},
            {"instruction": "Discuss", "tools": [_tool("explain", MARK)]},
        ]})

    def test_two_open_tool_cards_need_no_synthetic_answer_between_them(self) -> None:
        # Arrange
        sut = self._open_cards()
        first = self._stdout(sut.start())

        # Act
        second = self._stdout(sut.next())

        # Assert
        self.assertTrue(first.endswith("NEXT\n  next\n"))
        self.assertIn("explain()", second)
        self.assertNotIn("lookup", second)
        self.assertNotIn("INPUTS", second)
        self.assertFalse((self.base / "unexpected").exists())

    def test_an_unnamed_handoff_still_works_if_supplied(self) -> None:
        # Arrange
        sut = self._open_cards()
        self._stdout(sut.start())

        # Act
        second = self._stdout(sut.next("@result=Build 842"))

        # Assert
        self.assertIn("INPUTS\nPrevious result:\n  Build 842", second)

    def test_offline_tool_cards_can_advance_without_a_handoff(self) -> None:
        # Arrange
        sut = self._open_cards()
        case = self.base / "case.json"
        self._stdout(sut.command("mock", "--template", str(case)))

        # Act
        result = self._stdout(sut.command("mock", str(case)))

        # Assert
        self.assertEqual(json.loads(case.read_bytes())["steps"]["1"], [{"answer": ""}])
        self.assertTrue(json.loads(result)["passed"])

    def test_a_tool_card_with_an_output_still_requires_that_output(self) -> None:
        # Arrange
        sut = self._two_cards()
        self._stdout(sut.start())

        # Act
        failure = self._blocked(sut.next())

        # Assert
        self.assertIn("summary=<value>", failure)
        self._progress(0)

    def test_next_replaces_the_tool_list_without_repeating_setup_or_prior_tools(self) -> None:
        # Arrange
        sut = self._two_cards()
        first = self._stdout(sut.start())

        # Act
        second = self._stdout(sut.next("summary=ready"))

        # Assert
        self.assertIn("TOOLS\n  first()", first)
        self.assertNotIn("second()", first)
        self.assertEqual(second, "[2] Step 2\n\nCheck\n\nTOOLS\n  second() — Ask for second.\n\nNEXT\n  next\n")
        self.assertFalse((self.base / "unexpected").exists())

    def test_only_arguments_the_model_supplies_appear_in_the_signature(self) -> None:
        # Arrange
        tool = _tool(inputs=("project",), arguments=("build_id", "stage"))
        sut = self._copy({"name": "Review", "steps": [
            {"instruction": "Read", "tools": [tool], "inputs": ["project"]},
        ]})
        self._stdout(sut.start("project=sample"))

        # Act
        menu = self._stdout(sut.tool())

        # Assert
        self.assertEqual(menu, "TOOLS\n  details(build_id, stage) — Ask for details.\n")

    def test_a_tool_from_a_future_instruction_is_unavailable(self) -> None:
        # Arrange
        sut = self._two_cards()
        self._stdout(sut.start())

        # Act
        result = sut.tool("second")

        # Assert
        self.assertIn("unavailable", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())

    def test_a_tool_from_a_previous_instruction_is_unavailable(self) -> None:
        # Arrange
        sut = self._two_cards()
        self._stdout(sut.start())
        self._stdout(sut.next("summary=ok"))

        # Act
        result = sut.tool("first")

        # Assert
        self.assertIn("unavailable", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())
        self.assertEqual(self._progress(1), {"summary": "ok"})

    def test_a_script_path_cannot_be_used_as_a_tool_name(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK))

        # Act
        result = sut.tool("scripts/tool-1-details.py")

        # Assert
        self.assertIn("unavailable", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())

    def test_changed_tool_code_in_the_plan_requires_a_fresh_run(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK))
        plan = self.copy / "skill.toml"
        text = plan.read_text(encoding="utf-8")
        plan.write_text(text.replace("unexpected", "changed"), encoding="utf-8")

        # Act
        result = sut.tool("details")

        # Assert
        self.assertIn("different plan", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())

    def test_a_finished_run_has_no_tools(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK))
        self._stdout(sut.next())

        # Act
        result = sut.tool("details")

        # Assert
        self.assertIn("complete", self._error(result))
        self.assertFalse((self.base / "unexpected").exists())

    def test_listing_tools_preserves_the_current_instruction(self) -> None:
        # Arrange
        sut = self._start(_tool(script=MARK))

        # Act
        menu = self._stdout(sut.tool())

        # Assert
        self.assertIn("Ask for details.", menu)
        self.assertNotIn("unexpected", menu)
        self.assertFalse((self.base / "unexpected").exists())
        self.assertEqual(self._progress(0), {})

    def test_missing_tool_file_reports_a_failure_only_when_called(self) -> None:
        # Arrange
        sut = self._start(_tool())
        (self.copy / "scripts/tool-1-details.py").unlink()

        # Act
        result = sut.tool("details")

        # Assert
        self.assertIn("tool-1-details.py", self._error(result))
        self.assertEqual(self._progress(0), {})

    def test_section_tool_accepts_a_long_file_argument_and_imports_a_shared_module(self) -> None:
        # Arrange
        content = 'Café 🍐 "A=B"\r\n' * 2000
        self.document.write_bytes(content.encode("utf-8"))
        tool = _tool(script="import sys\nfrom shared.echo import emit\nemit(sys.argv[1])", arguments=("notes",))
        sut = self._copy({"name": "Review", "steps": [
            {"section": {"name": "Inspect", "count": 1}, "instruction": "Inspect.", "tools": [tool],
             "modules": {"echo": "import sys\ndef emit(text: str) -> None:\n    sys.stdout.buffer.write(text.encode())"}},
        ]})
        self._stdout(sut.start())

        # Act
        shown = sut.tool("details", "--value-file", f"notes={self.document}")

        # Assert
        self.assertEqual(shown.returncode, 0, shown.stderr)
        self.assertEqual(shown.stdout, content.encode("utf-8"))
        self.assertTrue((self.copy / "scripts/01-inspect/tool-1-details.py").is_file())
        self.assertEqual(list(self.base.rglob("values.json")), [])
        self._progress(0)

    def test_grouping_a_tool_card_preserves_its_open_checkpoint(self) -> None:
        # Arrange
        card = {"instruction": "Inspect.", "tools": [_tool(script="print('details')")]}
        saved = self.library.change("create", {"name": "Review", "steps": [card]})
        sut = SkillRun(self.base, self.folder / "review", self.run_dir)
        self._stdout(sut.start())
        grouped = dict(card, section={"name": "Inspect", "count": 1})
        self.library.change("save", dict(saved, steps=[grouped]))

        # Act
        output = sut.tool("details")

        # Assert
        self.assertEqual(self._stdout(output), "details\n")
        self.assertFalse((sut.skill / "scripts/tool-1-details.py").exists())
        self._progress(0)

    def test_tool_timeout_does_not_block_completion(self) -> None:
        # Arrange
        sut = self._start(_tool(script="import time\ntime.sleep(20)"), timeout_seconds=1)

        # Act
        result = sut.tool("details")

        # Assert
        self.assertIn("timed out", self._error(result))
        self.assertEqual(self._stdout(sut.next()), "DONE\n")

    def test_same_tool_name_on_two_cards_selects_the_current_file(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"instruction": "First", "tools": [_tool(script="print(1)")], "output": "answer"},
            {"instruction": "Second", "tools": [_tool(script="print(2)")]},
        ]})
        self._stdout(sut.start())
        first = self._stdout(sut.tool("details"))
        self._stdout(sut.next("answer=ok"))

        # Act
        second = self._stdout(sut.tool("details"))

        # Assert
        self.assertEqual(first, "1\n")
        self.assertEqual(second, "2\n")

    def test_offline_model_samples_do_not_invoke_tools_even_with_real_execution_enabled(self) -> None:
        # Arrange
        marker = self.base / "unexpected"
        source = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
        sut = self._copy({"name": "Inspect", "steps": [
            {"instruction": "Inspect", "tools": [_tool(script=source)]},
        ]})
        case = self.base / "offline.json"
        self._stdout(sut.command("mock", "--template", str(case)))

        # Act
        result = sut.command("mock", str(case), "--allow-real")

        # Assert
        self.assertTrue(json.loads(self._stdout(result))["passed"])
        self.assertFalse(marker.exists())
        self.assertFalse(self.state.exists())
