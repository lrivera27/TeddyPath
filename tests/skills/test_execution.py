import tomllib
from typing import Final

from .fixture import COUNT, FORMAT, StandaloneSkill, folder_bytes


PROMPT: Final = 'Pick a name.\nPreserve """quotes""" and \\n.'
ECHO: Final = 'import sys\nprint(sys.argv[1], end="")\n'


class TemplateTests(StandaloneSkill):
    def test_single_script_returns_only_the_count(self) -> None:
        # Arrange
        sut = self._copy({"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})

        # Act
        result = sut.start(f"document={self.document}")

        # Assert
        self.assertEqual(self._stdout(result), "4\n")

    def test_script_can_be_called_directly(self) -> None:
        # Arrange
        sut = self._copy({"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})
        script = self.copy / "scripts/step-1.py"

        # Act
        result = sut.invoke(script, str(self.document))

        # Assert
        self.assertEqual(self._stdout(result), "4\n")

    def test_verified_template_preserves_mixed_line_endings_and_spaces(self) -> None:
        # Arrange
        source = "import sys\nsys.stdout.buffer.write(b'  A\\r\\nB\\n\\n  ')"
        sut = self._copy({"name": "Template", "steps": [{"script": source, "verify": "pass"}]})

        # Act
        result = sut.start()

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"  A\r\nB\n\n  ")
        self.assertEqual(result.stderr, b"")


class GreetingTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.greeting: dict[str, object] = {"name": "Greeting", "steps": [
            {"instruction": PROMPT, "output": "name"},
            {"script": ECHO, "inputs": ["name"]},
        ]}

    def test_saved_plan_preserves_multiline_instructions_and_source_as_data(self) -> None:
        # Arrange
        sut = self.library

        # Act
        sut.change("create", self.greeting)

        # Assert
        folder = self.folder / "greeting"
        contents = (folder / "skill.toml").read_text(encoding="utf-8")
        steps: list[dict[str, object]] = tomllib.loads(contents)["steps"]
        self.assertEqual(steps[0]["instruction"], PROMPT)
        self.assertEqual(steps[1]["source"], ECHO)
        self.assertIn("stdout exactly", (folder / "SKILL.md").read_text(encoding="utf-8"))

    def test_answer_whitespace_survives_a_final_script(self) -> None:
        # Arrange
        sut = self._copy(self.greeting)
        first = self._stdout(sut.start())

        # Act
        result = sut.next("name=  Zoë  ")

        # Assert
        self.assertIn(PROMPT, first)
        self.assertEqual(self._stdout(result), "  Zoë  ")


class ScriptChainTests(StandaloneSkill):
    def test_missing_input_creates_no_checkpoint(self) -> None:
        # Arrange
        sut = self._copy(self.data)

        # Act
        result = sut.start("title=Notes")

        # Assert
        self.assertIn("document", self._blocked(result))
        self.assertFalse(self.state.exists())

    def test_chain_runs_from_an_unrelated_folder_without_modifying_the_skill_or_input(self) -> None:
        # Arrange
        sut = self._copy(self.data)
        before = folder_bytes(self.copy)
        self._blocked(sut.start("title=Notes"))

        # Act
        result = sut.start(f"document={self.document}", "title=Café = Notes")

        # Assert
        self.assertEqual(self._stdout(result), "4 words in Café = Notes\n")
        self.assertEqual(self._progress(2)["summary"], "4 words in Café = Notes")
        self.assertEqual(folder_bytes(self.copy), before)
        self.assertEqual(self.document.read_text(encoding="utf-8"), "one\ntwo three 🍐")

    def test_next_does_not_repeat_a_completed_chain(self) -> None:
        # Arrange
        sut = self._copy(self.data)
        self._stdout(sut.start(f"document={self.document}", "title=Café = Notes"))

        # Act
        result = sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")

    def test_start_refuses_to_reuse_a_finished_run(self) -> None:
        # Arrange
        sut = self._copy(self.data)
        before = folder_bytes(self.copy)
        self._stdout(sut.start(f"document={self.document}", "title=Café = Notes"))
        self._stdout(sut.next())

        # Act
        result = sut.start(f"document={self.document}", "title=test")

        # Assert
        self.assertIn("exists", self._blocked(result).lower())
        self.assertEqual(self._progress(2)["summary"], "4 words in Café = Notes")
        self.assertEqual(folder_bytes(self.copy), before)
        self.assertEqual(self.document.read_text(encoding="utf-8"), "one\ntwo three 🍐")


class RepeatedPassTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy({"name": "Repeat", "steps": [
            {"instruction": "Choose a count", "output": "count"},
            {"script": FORMAT, "inputs": ["count", "title"], "output": "summary",
             "loop_from": 1, "passes": 2},
            {"instruction": "Report", "inputs": ["summary"]},
        ]})

    def test_missing_answer_on_second_pass_keeps_the_first_result(self) -> None:
        # Arrange
        first = self._stdout(self.sut.start("title=notes"))
        second = self._stdout(self.sut.next("count=1"))

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("Choose a count", first)
        self.assertIn("Choose a count", second)
        self.assertIn("count", self._blocked(result))
        self.assertEqual(self._progress(2)["count"], "1")

    def test_retry_passes_the_last_result_to_the_report(self) -> None:
        # Arrange
        self._stdout(self.sut.start("title=notes"))
        self._stdout(self.sut.next("count=1"))
        self._blocked(self.sut.next())

        # Act
        result = self.sut.next("count=3")

        # Assert
        self.assertIn("3 words in notes", self._stdout(result))

    def test_loop_finishes_after_acknowledging_the_final_report(self) -> None:
        # Arrange
        self._stdout(self.sut.start("title=notes"))
        self._stdout(self.sut.next("count=1"))
        self._blocked(self.sut.next())
        self._stdout(self.sut.next("count=3"))

        # Act
        result = self.sut.next()

        # Assert
        self.assertIn("DONE", self._stdout(result))
