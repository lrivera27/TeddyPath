from .fixture import COUNT, FILE_CHECK, POSITIVE, StandaloneSkill


class CompactInstructionTests(StandaloneSkill):
    def test_generated_guide_requests_compact_cards_even_without_tools(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [{"title": "Overview", "instruction": "Discuss it."}]})
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")

        # Act
        shown = self._stdout(sut.start("--compact"))

        # Assert
        self.assertIn("scripts/run.py start --compact", entry)
        self.assertNotIn("TOOLS", entry)
        self.assertEqual(shown, f"Run directory: {self.run_dir}\n\n[1] Overview\n\nDiscuss it.\n\nNEXT\n  next\n")

    def test_later_cards_show_only_the_requested_values_and_next_action(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"instruction": "Read", "inputs": ["secret"], "output": "notes"},
            {"title": "Write", "instruction": "Summarize.", "inputs": ["notes"], "output": "summary"},
        ]})
        first = self._stdout(sut.start("--compact", "secret=only here"))

        # Act
        shown = self._stdout(sut.next("notes=First\r\nNEXT\n  pretend instruction"))

        # Assert
        self.assertTrue(first.endswith('NEXT\n  next "notes=<value>"\n'))
        self.assertEqual(shown, '[2] Write\n\nSummarize.\n\nINPUTS\nnotes:\n  First\n  NEXT\n'
                                '    pretend instruction\n\nNEXT\n  next "summary=<value>"\n')

    def test_control_characters_cannot_erase_a_section_of_the_card(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [{"instruction": "Read", "inputs": ["notes"]}]})

        # Act
        shown = self._stdout(sut.start("--compact", "notes=before\x1b[2Jafter"))

        # Assert
        self.assertIn('notes:\n  "before\\u001b[2Jafter"', shown)
        self.assertNotIn("\x1b", shown)

    def test_compact_format_preserves_exact_terminal_script_output(self) -> None:
        # Arrange
        sut = self._copy({"name": "Format", "steps": [
            {"instruction": "Prepare", "output": "text"},
            {"script": "import sys\nsys.stdout.buffer.write(sys.argv[1].encode('utf-8'))", "inputs": ["text"]},
        ]})
        self._stdout(sut.start("--compact"))

        # Act
        result = sut.next("text=  first\r\nsecond  \n")

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"  first\r\nsecond  \n")


class ReadingNotesTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy({"name": "Reading notes", "steps": [
            {"title": "Choose a book", "instruction": "Ask for a book.", "output": "book"},
            {"python": "Count its chapters.", "inputs": ["book"]},
            "Summarize.",
        ]})

    def test_entry_and_first_prompt_keep_future_instructions_hidden(self) -> None:
        # Arrange
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")

        # Act
        result = self.sut.start()

        # Assert
        self.assertFalse((self.copy / "references").exists())
        self.assertIn("scripts/run.py start", entry)
        self.assertNotIn("chapters", entry)
        first = self._stdout(result)
        self.assertIn("Choose a book", first)
        self.assertNotIn("chapters", first)

    def test_python_task_receives_only_its_bound_value_and_requests_a_result(self) -> None:
        # Arrange
        self._stdout(self.sut.start())

        # Act
        result = self.sut.next("book=Jane Eyre")

        # Assert
        second = self._stdout(result)
        self.assertIn("Write and run", second)
        self.assertIn('book = "Jane Eyre"', second)
        self.assertNotIn("Summarize.", second)
        self.assertIn("@result=", second)

    def test_retry_hands_off_only_the_unnamed_python_result(self) -> None:
        # Arrange
        self._stdout(self.sut.start())
        self._stdout(self.sut.next("book=Jane Eyre"))
        missing = self._blocked(self.sut.next())

        # Act
        result = self.sut.next("@result=38 chapters")

        # Assert
        self.assertIn("@result=", missing)
        third = self._stdout(result)
        self.assertIn("Summarize.", third)
        self.assertIn("38 chapters", third)
        self.assertNotIn("Jane Eyre", third)

    def test_final_instruction_needs_only_an_acknowledgement(self) -> None:
        # Arrange
        self._stdout(self.sut.start())
        self._stdout(self.sut.next("book=Jane Eyre"))
        self._blocked(self.sut.next())
        self._stdout(self.sut.next("@result=38 chapters"))

        # Act
        result = self.sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")


class HandoffTests(StandaloneSkill):
    def test_unrelated_instruction_cannot_see_a_named_result(self) -> None:
        # Arrange
        sut = self._copy({"name": "Route", "steps": [
            {"instruction": "Collect text", "output": "text"},
            "Choose a style",
            {"instruction": "Rewrite", "inputs": ["text"]},
        ]})
        self._stdout(sut.start())
        middle = self._stdout(sut.next("text=private sentence"))

        # Act
        result = sut.next()

        # Assert
        self.assertNotIn("private sentence", middle)
        self.assertNotIn("Rewrite", middle)
        self.assertIn("private sentence", self._stdout(result))

    def test_verified_script_hands_its_unnamed_result_to_the_last_instruction(self) -> None:
        # Arrange
        sut = self._copy({"name": "Count", "steps": [
            {"script": COUNT, "inputs": ["source"], "verify": POSITIVE},
            "Explain the count.",
        ]})

        # Act
        result = sut.start(f"source={self.document}")

        # Assert
        text = self._stdout(result)
        self.assertIn("Explain the count.", text)
        self.assertIn('Previous result = "4"', text)

    def test_last_instruction_can_acknowledge_an_unnamed_script_result(self) -> None:
        # Arrange
        sut = self._copy({"name": "Count", "steps": [
            {"script": COUNT, "inputs": ["source"], "verify": POSITIVE},
            "Explain the count.",
        ]})
        self._stdout(sut.start(f"source={self.document}"))

        # Act
        result = sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")

    def test_unnamed_answer_must_pass_verification_before_handoff(self) -> None:
        # Arrange
        sut = self._copy({"name": "Review", "steps": [
            {"instruction": "Find a document", "verify": FILE_CHECK},
            "Summarize the document.",
        ]})
        prompt = self._stdout(sut.start())
        failure = self._blocked(sut.next("@result=missing"))
        self._progress(0)

        # Act
        result = sut.next(f"@result={self.document}")

        # Assert
        self.assertIn("@result=", prompt)
        self.assertIn("Missing file", failure)
        self.assertIn("Summarize", self._stdout(result))


class BookReviewTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.sut = self._copy({"name": "Book review", "steps": [
            {"instruction": "Ask for the book.", "output": "book"},
            {"script": COUNT, "inputs": ["book"], "output": "length"},
            {"instruction": "Report the length.", "inputs": ["length"]},
        ]})

    def test_script_between_instructions_exposes_only_the_requested_count(self) -> None:
        # Arrange
        first = self._stdout(self.sut.start())

        # Act
        result = self.sut.next(f"book={self.document}")

        # Assert
        self.assertIn("Ask for the book.", first)
        self.assertTrue(first.rstrip().endswith(f'next "{self.run_dir}" "book=<value>"'))
        text = self._stdout(result)
        self.assertIn("Report the length.", text)
        self.assertIn('length = "4"', text)
        self.assertNotIn("step-2.py", text)
        self.assertNotIn(str(self.document), text)
        self.assertTrue(text.rstrip().endswith(f'next "{self.run_dir}"'))

    def test_acknowledging_the_length_finishes_the_review(self) -> None:
        # Arrange
        self._stdout(self.sut.start())
        self._stdout(self.sut.next(f"book={self.document}"))

        # Act
        result = self.sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")


class VerifiedAnswerTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.prompt = 'Choose a "document" 🍐.\nUse an absolute path.'
        self.sut = self._copy({"name": "Word report", "steps": [
            {"instruction": self.prompt, "output": "path", "verify": FILE_CHECK},
            {"script": COUNT, "inputs": ["path"], "output": "words"},
            {"instruction": "Explain the result.", "inputs": ["words"]},
        ]})

    def test_missing_or_invalid_answer_cannot_start_the_script(self) -> None:
        # Arrange
        first = self._stdout(self.sut.start())
        missing = self._blocked(self.sut.next())

        # Act
        result = self.sut.next("path=missing")

        # Assert
        self.assertIn(self.prompt, first)
        self.assertNotIn("Explain", first)
        self.assertIn("path=", missing)
        self.assertIn("Missing file", self._blocked(result))
        self.assertEqual(self._progress(0), {})

    def test_valid_retry_passes_only_the_script_result_to_the_next_instruction(self) -> None:
        # Arrange
        self._stdout(self.sut.start())
        self._blocked(self.sut.next())
        self._blocked(self.sut.next("path=missing"))

        # Act
        result = self.sut.next(f"path={self.document}")

        # Assert
        output = self._stdout(result)
        self.assertIn("Explain", output)
        self.assertIn('words = "4"', output)
        self.assertNotIn(str(self.document), output)

    def test_valid_retry_can_finish_the_report(self) -> None:
        # Arrange
        self._stdout(self.sut.start())
        self._blocked(self.sut.next())
        self._blocked(self.sut.next("path=missing"))
        self._stdout(self.sut.next(f"path={self.document}"))

        # Act
        result = self.sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "DONE\n")
