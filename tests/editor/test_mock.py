"""The editor and the exported helper must agree on a draft's offline test."""
import json
from pathlib import Path
from typing import cast

from teddypath.editor import Editor
from teddypath.runner import MockCase, MockReport
from tests.skills.fixture import SkillLibrary, SkillRun, folder_bytes


class EditorMockTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.sut = Editor(self.profile)
        self.case: MockCase = {"inputs": {"document": "demo", "title": "Café"}, "steps": {
            "1": [{"stdout": "42\n", "check": True}], "2": [{"stdout": "42 words in Café\n"}],
        }}

    def _run(self, data: dict[str, object], case: MockCase) -> MockReport:
        request = dict(data, mock=json.dumps(case))
        response = self.sut.request("POST", "/mock/run", request)
        return cast(MockReport, response)

    def _invalid(self, raw: str) -> str:
        with self.assertRaises(ValueError) as error:
            self.sut.request("POST", "/mock/load", dict(self.data, mock=raw))
        return str(error.exception)

    def test_draft_mock_matches_the_copied_runner_without_saving_any_samples(self) -> None:
        # Arrange
        saved = self.library.change("create", self.data)
        copy = Path(str(saved["destination"]))
        sut = SkillRun(self.base, copy, self.base)
        path = self.base / "case.json"
        path.write_text(json.dumps(self.case), encoding="utf-8")
        before = folder_bytes(self.profile)
        bundle = folder_bytes(copy)
        expected = self._run(self.data, self.case)

        # Act
        result = sut.command("mock", str(path))

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), expected)
        self.assertEqual(folder_bytes(self.profile), before)
        self.assertEqual(folder_bytes(copy), bundle)
        self.assertNotIn(b"42 words", (copy / "skill.toml").read_bytes())

    def test_unimplemented_briefs_can_be_tested_before_publication(self) -> None:
        # Arrange
        data: dict[str, object] = {"name": "Draft", "steps": [{"brief": "Create the invoice."}]}
        case: MockCase = {"inputs": {}, "steps": {"1": [{"stdout": "mock\n"}]}}
        sut = self._run

        # Act
        report = sut(data, case)

        # Assert
        self.assertEqual(report["actual"]["stdout"], "mock\n")
        self.assertFalse(self.library.file.exists())
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_invalid_plan_cannot_generate_a_mock(self) -> None:
        # Arrange
        data: dict[str, object] = {"name": "Invalid", "steps": [{"script": "return 1"}]}

        # Act
        with self.assertRaises(ValueError) as problem:
            self.sut.request("POST", "/mock/template", data)

        # Assert
        self.assertIn("Python script", str(problem.exception))
        self.assertFalse(self.library.file.exists())
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_template_does_not_copy_source_inputs_or_instructions(self) -> None:
        # Arrange
        inputs = {"document": "Sample document", "title": "Sample title"}

        # Act
        template = self.sut.request("POST", "/mock/template", self.data)

        # Assert
        self.assertEqual(template, {"inputs": inputs, "steps": {
            "1": [{"stdout": "Sample count\n", "check": True}], "2": [{"stdout": "Sample summary\n"}],
        }})

    def test_duplicate_json_keys_are_rejected_instead_of_replacing_the_first_reply(self) -> None:
        # Arrange
        sut = self._invalid

        # Act
        reason = sut('{"steps": {}, "steps": {}}')

        # Assert
        self.assertIn("only once", reason)

    def test_a_missing_input_cannot_use_a_saved_path(self) -> None:
        # Arrange
        sut = self._invalid
        del self.case["inputs"]["document"]

        # Act
        reason = sut(json.dumps(self.case))

        # Assert
        self.assertIn("document", reason)

    def test_unknown_steps_are_rejected_on_load(self) -> None:
        # Arrange
        sut = self._invalid
        self.case["steps"]["extra"] = [{"stdout": "unexpected"}]

        # Act
        reason = sut(json.dumps(self.case))

        # Assert
        self.assertIn("Expected mock steps", reason)

    def test_mock_checks_require_booleans(self) -> None:
        # Arrange
        sut = self._invalid
        raw = json.dumps(self.case).replace("true", "1")

        # Act
        reason = sut(raw)

        # Assert
        self.assertIn("true or false", reason)

    def test_a_route_that_never_exits_has_a_bounded_trace(self) -> None:
        # Arrange
        sut = self._run
        data: dict[str, object] = {"name": "Repeat", "steps": [
            {"id": "go", "script": "print('stop')", "routes": {"again": "go", "stop": "END"}},
        ]}
        case: MockCase = {"inputs": {}, "steps": {"go": [{"stdout": "again"}]}}

        # Act
        with self.assertRaises(ValueError) as error:
            sut(data, case)

        # Assert
        self.assertIn("step limit", str(error.exception))
        self.assertFalse(self.library.file.exists())
