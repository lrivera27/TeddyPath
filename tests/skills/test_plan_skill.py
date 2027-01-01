from dataclasses import dataclass

from teddypath.editor import Editor

from .fixture import SkillLibrary


@dataclass(frozen=True)
class _InvalidPlan:
    field: str
    steps: list[dict[str, object]]


class PlanValidationTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.marker = self.base / "script started"
        self.source = f"from pathlib import Path\nPath({str(self.marker)!r}).touch()\n"

    def test_editor_reports_the_offending_field_without_writing_or_running_code(self) -> None:
        # Arrange
        sut = Editor(self.profile)
        cases = self._invalid_plans()

        # Act
        self._check_plan_errors(sut, cases)

        # Assert
        self._assert_untouched()

    def test_invalid_preview_creates_no_draft_or_files(self) -> None:
        # Arrange
        cases = self._invalid_plans()

        # Act
        self._reject_plans(cases, preview=True)

        # Assert
        self._assert_untouched()

    def test_invalid_install_creates_no_draft_or_files(self) -> None:
        # Arrange
        cases = self._invalid_plans()

        # Act
        self._reject_plans(cases, preview=False)

        # Assert
        self._assert_untouched()

    def test_publishing_valid_code_runs_neither_script_nor_verifier(self) -> None:
        # Arrange
        sut = self.library
        step = {"script": self.source, "verify": self.source}

        # Act
        sut.change("create", {"name": "Notes", "steps": [step]})

        # Assert
        self.assertFalse(self.marker.exists())

    def test_invalid_loop_definitions_cannot_install(self) -> None:
        # Arrange
        cases: list[dict[str, int]] = [
            {"passes": True},
            {"passes": 101},
            {"passes": 2, "loop_from": 3},
            {"passes": 2, "loop_from": 1},
        ]

        # Act
        self._reject_loops(cases)

        # Assert
        self._assert_untouched()

    def _invalid_plans(self) -> list[_InvalidPlan]:
        tool = {"name": "lookup", "description": "Find a build.", "script": self.source}
        return [
            _InvalidPlan("tools", [{"script": self.source, "tools": [tool]}]),
            _InvalidPlan("tools", [{"brief": "Compile", "tools": [tool]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": {}}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [tool, dict(tool, name="Lookup")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, name="../tool")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, description=" ")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, path="file.py")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, script="def broken(")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, script="import external")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, script=" ")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, arguments=["x", "x"])]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, arguments="x")]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, arguments=["bad name"])]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "tools": [dict(tool, inputs=["missing"])]}]),
            _InvalidPlan("tools", [{"instruction": "Ask", "inputs": ["x"],
                                    "tools": [dict(tool, inputs=["x"], arguments=["x"])]}]),
            _InvalidPlan("script", [{"script": "def broken("}]),
            _InvalidPlan("script", [{"script": "return 1"}]),
            _InvalidPlan("verify", [{"script": self.source, "verify": "break"}]),
            _InvalidPlan("script", [{"script": "import scripts.local_helper"}]),
            _InvalidPlan("verify", [{"script": self.source, "verify": "from . import helper"}]),
            _InvalidPlan("script", [{"script": "type Alias = str"}]),
            _InvalidPlan("verify", [{"script": self.source, "verify": "   "}]),
            _InvalidPlan("output", [{"instruction": "Ask", "output": "bad name"}]),
            _InvalidPlan("inputs", [{"script": self.source, "inputs": ["x", "x"]}]),
            _InvalidPlan("inputs", [{"script": self.source, "inputs": ["x"]}, {"instruction": "Do", "output": "x"}]),
            _InvalidPlan("output", [{"script": self.source, "output": "x"}, {"script": self.source, "output": "x"}]),
        ]

    def _check_plan_errors(self, sut: Editor, cases: list[_InvalidPlan]) -> None:
        for case in cases:
            with self.subTest(steps=case.steps):
                result = sut.request("POST", "/plan", {"name": "Notes", "steps": case.steps})
                assert isinstance(result, dict)
                self.assertEqual(result["field"], case.field)

    def _reject_plans(self, cases: list[_InvalidPlan], *, preview: bool) -> None:
        sut = self.library
        for case in cases:
            with self.subTest(steps=case.steps), self.assertRaises(ValueError):
                sut.change("create", {"name": "Notes", "steps": case.steps, "preview": preview})

    def _reject_loops(self, cases: list[dict[str, int]]) -> None:
        sut = self.library
        for invalid in cases:
            with self.subTest(settings=invalid), self.assertRaises(ValueError):
                sut.change("create", {"name": "Invalid", "steps": [
                    {"instruction": "First", "passes": 2},
                    {"instruction": "Last", **invalid},
                ]})

    def _assert_untouched(self) -> None:
        self.assertFalse(self.library.file.exists())
        self.assertEqual(list(self.folder.iterdir()), [])
        self.assertFalse(self.marker.exists())
