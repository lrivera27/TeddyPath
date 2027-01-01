"""Sections group existing cards without becoming extra steps in a run."""
import json
from pathlib import Path
import shutil
import tomllib

from teddypath.library import Library

from .fixture import COUNT, POSITIVE, SkillLibrary, StandaloneSkill, folder_bytes


def _review() -> dict[str, object]:
    return {"name": "Review expenses", "steps": [
        {"script": "import sys\nprint('review' if int(sys.argv[1]) > 100 else 'skip')",
         "inputs": ["amount"], "routes": {"review": "ask", "skip": "report"}},
        {"section": {"name": "Approval", "count": 2, "instruction": "Use the receipt as evidence."},
         "id": "ask", "instruction": "Ask for approval.", "inputs": ["amount"], "output": "decision",
         "verify": "import sys\nif sys.stdin.read().strip() not in ('approve', 'hold', 'retry'): sys.exit('Bad decision')"},
        {"script": "import sys\nprint(sys.argv[1])", "inputs": ["decision"],
         "routes": {"approve": "report", "hold": "note", "retry": "ask"}},
        {"section": {"name": "Exception", "count": 1, "instruction": "Record the missing evidence."},
         "id": "note", "instruction": "Ask for a reason."},
        {"id": "report", "instruction": "Draft the expense report.", "output": "report"},
        {"script": "import sys\nprint(sys.argv[1], end='  ')", "inputs": ["report"]},
    ]}


class SectionRunTests(StandaloneSkill):
    def test_copied_skill_shows_only_the_relevant_guide_and_resumes_the_parent(self) -> None:
        # Arrange
        sut = self._copy(_review())
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")
        first = self._stdout(sut.start("amount=150"))
        reference = first.partition("[Guide](")[2].partition(")")[0]
        guide = (self.copy / reference).read_text(encoding="utf-8")

        # Act
        parent = self._stdout(sut.next("decision=approve"))

        # Assert
        self.assertIn("[Approval](scripts/02-approval/GUIDE.md)", entry)
        self.assertNotIn("Use the receipt", entry)
        self.assertNotIn("Ask for approval", entry)
        self.assertIn("Use the receipt as evidence.", guide)
        self.assertIn("[main plan](../../SKILL.md)", guide)
        self.assertNotIn("Record the missing evidence", guide)
        self.assertEqual(reference, "scripts/02-approval/GUIDE.md")
        self.assertIn("Ask for approval.", first)
        self.assertNotIn("04-exception", first)
        self.assertNotIn("Draft the expense report.", first)
        self.assertIn("Main plan · Card 5", parent)
        self.assertNotIn("GUIDE.md", parent)
        self.assertEqual(sut.next("report=Approved").stdout, b"Approved  ")

    def test_failed_check_stays_in_the_section_and_corrected_answer_can_branch(self) -> None:
        # Arrange
        sut = self._copy(_review())
        self._stdout(sut.start("amount=150"))
        blocked = self._blocked(sut.next("decision=maybe"))
        pending = self._progress(1)

        # Act
        other = self._stdout(sut.next("decision=hold"))

        # Assert
        self.assertIn("Bad decision", blocked)
        self.assertNotIn("decision", pending)
        self.assertIn("scripts/04-exception/GUIDE.md", other)
        self.assertNotIn("02-approval", other)
        parent = self._stdout(sut.next("@result=Receipt missing"))
        self.assertIn("Main plan · Card 5", parent)
        self.assertIn("Receipt missing", parent)

    def test_internal_retry_returns_to_the_same_section(self) -> None:
        # Arrange
        sut = self._copy(_review())
        first = self._stdout(sut.start("amount=150"))

        # Act
        again = self._stdout(sut.next("decision=retry"))

        # Assert
        self.assertEqual(again, first)

    def test_bypassed_section_exposes_no_guide_or_instruction(self) -> None:
        # Arrange
        sut = self._copy(_review())
        shutil.rmtree(self.copy / "scripts/02-approval")
        shutil.rmtree(self.copy / "scripts/04-exception")

        # Act
        result = self._stdout(sut.start("amount=20"))

        # Assert
        self.assertIn("Draft the expense report.", result)
        self.assertNotIn("GUIDE.md", result)
        self.assertNotIn("approval", result)
        self.assertEqual(sut.next("report=Small expense").stdout, b"Small expense  ")

    def test_fixed_script_section_repeats_and_preserves_verified_output(self) -> None:
        # Arrange
        sut = self._copy({"name": "Words", "steps": [
            {"section": {"name": "Read", "count": 1}, "passes": 2,
             "script": COUNT, "verify": POSITIVE, "inputs": ["text"], "output": "words"},
            {"script": "import sys\nprint(sys.argv[1], end='  ')", "inputs": ["words"]},
        ]})

        # Act
        result = sut.start("text=" + str(self.document))

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"4  ")
        self.assertEqual(self._progress(3)["words"], "4")
        self.assertTrue((self.copy / "scripts/01-read/GUIDE.md").is_file())

    def test_branches_can_cross_both_ways_and_start_in_the_middle_of_a_section(self) -> None:
        # Arrange
        sut = self._copy({"name": "Route review", "steps": [
            {"script": "print('fast')", "routes": {"full": "first", "fast": "middle"}},
            {"id": "first", "section": {"name": "Inspect", "count": 2},
             "instruction": "Compare details.", "next_step": "done"},
            {"id": "middle", "instruction": "Choose evidence.", "next_step": "proof"},
            {"id": "revise", "section": {"name": "Evidence", "count": 2},
             "instruction": "Correct the record.", "next_step": "first"},
            {"id": "proof", "script": "print('revise')", "routes": {"revise": "revise", "ok": "done"}},
            {"id": "done", "instruction": "Finish."},
        ]})

        # Act
        middle = self._stdout(sut.start())
        revise = self._stdout(sut.next())
        first = self._stdout(sut.next("@result=Corrected"))
        done = self._stdout(sut.next("@result=Matches"))

        # Assert
        self.assertIn("Card 3 · [Guide](scripts/02-inspect/GUIDE.md)", middle)
        self.assertIn("Card 4 · [Guide](scripts/04-evidence/GUIDE.md)", revise)
        self.assertIn("Card 2 · [Guide](scripts/02-inspect/GUIDE.md)", first)
        self.assertIn("Main plan · Card 6", done)
        self.assertEqual(self._stdout(sut.next()).strip(), "DONE")

    def test_fixed_loop_can_begin_and_end_in_different_sections(self) -> None:
        # Arrange
        sut = self._copy({"name": "Read twice", "steps": [
            {"section": {"name": "Read", "count": 2}, "instruction": "Prepare."},
            {"instruction": "Read.", "output": "note"},
            {"section": {"name": "Check", "count": 1}, "inputs": ["note"],
             "script": "import sys\nprint(sys.argv[1])", "loop_from": 2, "passes": 2},
            {"script": "import sys\nprint(sys.argv[1], end='')", "inputs": ["note"]},
        ]})
        self._stdout(sut.start())
        first = self._stdout(sut.next("@result=Ready"))

        # Act
        again = self._stdout(sut.next("note=first"))
        result = self._stdout(sut.next("note=second"))

        # Assert
        self.assertIn("Card 2 · [Guide](scripts/01-read/GUIDE.md)", first)
        self.assertIn("Card 2 · [Guide](scripts/01-read/GUIDE.md)", again)
        self.assertIn('Previous result = "first"', again)
        self.assertEqual(result, "second")


class SectionBoardTests(SkillLibrary):
    def test_saved_flat_draft_needs_no_migration_and_republishes_the_same_files(self) -> None:
        # Arrange
        steps = ["Read", {"script": COUNT, "verify": POSITIVE, "inputs": ["document"], "output": "words",
                          "routes": {"0": "END", "3": "finish"}}, {"id": "finish", "inputs": ["words"], "python": "Report"}]
        stored = {"name": "Counts", "steps": steps, "id": "old", "revision": "one", "index": None,
                  "project": self.location, "description": "Count", "model_invocable": False,
                  "layout": [{"x": 1, "y": 2}, {"x": 3, "y": 4}, {"x": 5, "y": 6}]}
        self.library.file.write_text(json.dumps({"skills": [stored]}), encoding="utf-8")
        before = self.library.file.read_bytes()
        sut = Library(self.profile)

        # Act
        opened = sut.change("inspect", stored)
        unchanged = sut.file.read_bytes()
        saved = sut.change("save", opened)
        original = folder_bytes(self.folder)
        reopened = Library(self.profile).change("save", saved)

        # Assert
        self.assertEqual(unchanged, before)
        self.assertEqual(reopened["steps"], steps)
        self.assertEqual(reopened["layout"], stored["layout"])
        self.assertEqual(folder_bytes(self.folder), original)
        self.assertNotIn(b"Sections", original["counts/SKILL.md"])
        self.assertNotIn(b"section", original["counts/skill.toml"])
        self.assertEqual(original["counts/scripts/check-2.py"], POSITIVE.encode())
        self.assertEqual(original["counts/scripts/step-2.py"], COUNT.encode())

    def test_parent_and_child_positions_survive_reopening_without_changing_the_export(self) -> None:
        # Arrange
        saved = self.library.change("create", _review())
        layout: list[dict[str, object]] = [{"x": i, "y": 3} for i in range(6)]
        layout[1].update(section={"x": -99, "y": 222}, line="straight")
        moved = self.library.change("layout", dict(saved, layout=layout))
        sut = Library(self.profile)

        # Act
        reopened = sut.change("inspect", moved)

        # Assert
        self.assertEqual(reopened["steps"], saved["steps"])
        self.assertEqual(reopened["layout"], layout)
        self.assertFalse(reopened["pending"])
        document = self.folder / "review-expenses/skill.toml"
        steps: list[dict[str, object]] = tomllib.loads(document.read_text(encoding="utf-8"))["steps"]
        self.assertEqual(len(steps), 6)
        self.assertNotIn("layout", steps[1])

    def test_preview_enters_and_leaves_without_an_extra_step(self) -> None:
        # Arrange
        saved = self.library.change("create", _review())
        first = self.library.change("start", saved)
        sut = self.library

        # Act
        inside = sut.change("complete", dict(first, result="review"))
        route = sut.change("complete", inside)
        parent = sut.change("complete", dict(route, result="approve"))

        # Assert
        self.assertEqual(inside["section"], "Approval")
        self.assertEqual(inside["card"], 2)
        self.assertEqual(route["section"], "Approval")
        self.assertNotIn("section", parent)
        self.assertEqual(parent["card"], 5)

    def test_restore_recovers_a_section_and_its_layout_without_republishing_it(self) -> None:
        # Arrange
        steps = [{"instruction": "Read", "section": {"name": "Notes", "count": 2}}, "Summarize"]
        layout = [{"x": 4, "y": 5, "section": {"x": 40, "y": 50}}, {"x": 333, "y": 0}]
        saved = self.library.change("create", {"name": "Review", "steps": steps, "layout": layout})
        flat = self.library.change("save", dict(saved, steps=["Read", "Summarize"], layout=None))
        published = folder_bytes(self.folder)
        sut = Library(self.profile)

        # Act
        restored = sut.change("restore", dict(flat, version=1))

        # Assert
        self.assertEqual(restored["steps"], steps)
        self.assertEqual(restored["layout"], layout)
        self.assertTrue(restored["pending"])
        self.assertEqual(folder_bytes(self.folder), published)
        self.assertNotIn("review/scripts/01-notes/GUIDE.md", published)

    def test_externally_edited_guide_is_protected(self) -> None:
        # Arrange
        saved = self.library.change("create", _review())
        path = Path(str(saved["destination"])) / "scripts/02-approval/GUIDE.md"
        path.write_text("Keep this edit", encoding="utf-8")
        sut = self.library

        # Act
        with self.assertRaisesRegex(ValueError, "external edits"):
            sut.change("save", saved)

        # Assert
        self.assertEqual(path.read_text(encoding="utf-8"), "Keep this edit")

    def test_invalid_headers_and_broken_links_cannot_publish_partial_skills(self) -> None:
        # Arrange
        header = {"name": "Review", "count": 2}
        start = {"section": header, "instruction": "Read"}
        end = {"id": "middle", "instruction": "Edit"}
        sut = self.library

        # Act
        self._reject(sut, [start], "extend past")
        self._reject(sut, [start, start, end], "overlap")
        self._reject(sut, [start, end, start, end], "different name")
        self._reject(sut, [dict(start, next_step="missing"), end], "Unknown step ID")
        self._reject(sut, [dict(start, id="middle"), end], "Duplicate step ID")

        # Assert
        self.assertFalse(sut.file.exists())
        self.assertEqual(list(self.folder.iterdir()), [])

    def _reject(self, library: Library, steps: list[object], message: str) -> None:
        with self.subTest(steps=steps), self.assertRaisesRegex(ValueError, message):
            library.change("create", {"name": "Check", "steps": steps})
