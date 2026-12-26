"""Exercise saved folders with an isolated interpreter and no running editor."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
import tomllib
from typing import Final
import unittest
from unittest.mock import patch

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from teddypath.editor import Editor
from teddypath.library import Library


COUNT: Final = """\
from pathlib import Path
import sys

source: Path = Path(sys.argv[1])
if not source.is_file():
    sys.exit("Choose a text file")
print(len(source.read_text(encoding="utf-8").split()))
"""
FORMAT: Final = """\
import sys
print(f"{sys.argv[1]} words in {sys.argv[2]}")
"""
POSITIVE: Final = """\
import sys
if not sys.stdin.read().strip().isdigit() or len(sys.argv) != 2:
    sys.exit("Expected a word count and one input")
"""
FILE_CHECK: Final = """\
from pathlib import Path
import sys
if not Path(sys.stdin.read()).is_file():
    sys.exit("Missing file")
"""


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Skill test ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.profile = self.base / "Profile"
        self.folder = self.base / "Library"
        self.folder.mkdir()
        self.library = Library(self.profile)
        self.location = f"folder:{self.folder}"
        self.library.configure(self.location)
        self.document = self.base / "Café & notes.txt"
        self.document.write_text("one\ntwo three 🍐", encoding="utf-8")
        self.copy = self.base / "Separate copy"
        self.runner = self.copy / "scripts" / "run.py"
        self.run_dir = self.base / "Run folder"
        self.run_dir.mkdir()
        self.state = self.run_dir / "state.json"
        self.data: dict[str, object] = {"name": "Count words", "steps": [
            {"script": COUNT, "inputs": ["document"], "output": "count", "verify": POSITIVE},
            {"script": FORMAT, "inputs": ["count", "title"], "output": "summary"}
        ]}

    def _copy(self, data: dict[str, object]) -> None:
        saved = self.library.change("create", data)
        shutil.copytree(str(saved["destination"]), self.copy)
        shutil.rmtree(self.folder)
        shutil.rmtree(self.profile)

    def _command(self, script: Path, *args: str, blocked: bool = False) -> str:
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(script), *args],
            cwd=self.base, env=dict(os.environ, PATH="", LOCALAPPDATA=str(self.base)),
            capture_output=True, encoding="utf-8", timeout=10
        )
        if blocked:
            self.assertNotEqual(process.returncode, 0)
            self.assertTrue(process.stderr.startswith("BLOCKED:"), process.stderr)
            return process.stderr
        self.assertEqual(process.returncode, 0, process.stderr)
        return process.stdout

    def _progress(self, index: int) -> dict[str, str]:
        state: dict[str, object] = json.loads(self.state.read_bytes())
        self.assertEqual(state["index"], index)
        values = state["values"]
        assert isinstance(values, dict)
        return values

    def _start(self, *args: str, blocked: bool = False) -> str:
        return self._command(self.runner, "start", "--directory", str(self.run_dir), *args, blocked=blocked)

    def _next(self, *args: str, blocked: bool = False) -> str:
        return self._command(self.runner, "next", str(self.run_dir), *args, blocked=blocked)

    def test_loop_retries_the_pending_pass_and_returns_last_output(self) -> None:
        self._copy({"name": "Repeat", "steps": [
            {"instruction": "Choose a count", "output": "count"},
            {"script": FORMAT, "inputs": ["count", "title"], "output": "summary",
             "loop_from": 1, "passes": 2},
            {"instruction": "Report", "inputs": ["summary"]},
        ]})
        self.assertIn("Choose a count", self._start("title=notes"))
        self.assertIn("Choose a count", self._next("count=1"))
        self.assertIn("count", self._next(blocked=True))
        self.assertEqual(self._progress(2)["count"], "1")
        self.assertIn("3 words in notes", self._next("count=3"))
        self.assertIn("DONE", self._next())

    def test_loop_preview_and_private_board_settings(self) -> None:
        settings = [{"x": 22, "y": 0, "line": "hidden", "outgoing": "bottom"},
                    {"x": 22, "y": 220, "incoming": "top"}]
        saved = self.library.change("create", {
            "name": "Review", "steps": [{"instruction": "Read", "passes": 2}, "Report"],
            "snap": True, "lines": "straight", "layout": settings,
        })
        opened = Library(self.profile).change("inspect", saved)
        self.assertEqual(opened["layout"], settings)
        self.assertTrue(opened["snap"])
        self.assertEqual(opened["lines"], "straight")
        before = self.library.change("files", opened)
        moved = self.library.change("layout", dict(opened, lines="hidden", snap=False))
        self.assertEqual(before, self.library.change("files", moved))
        with self.assertRaises(ValueError):
            self.library.change("layout", dict(moved, lines="bad"))
        preview = self.library.change("start", moved)
        for card, visit in [(1, 1), (1, 2), (2, 1)]:
            self.assertEqual((preview["card"], preview["visit"]), (card, visit))
            preview = Library(self.profile).change("complete", preview)
        self.assertEqual(preview["mode"], "done")

    def test_loop_validation(self) -> None:
        for invalid in ({"passes": True}, {"passes": 101}, {"passes": 2, "loop_from": 3},
                        {"passes": 2, "loop_from": 1}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.library.change("create", {"name": "Invalid", "steps": [
                    {"instruction": "First", "passes": 2}, {"instruction": "Last", **invalid}]})
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_refine_then_import_and_resave(self) -> None:
        saved = self.library.change("create", {"name": "Count", "steps": [
            {"brief": "Count words", "inputs": ["document"], "output": "count", "verify": POSITIVE}]})
        folder = self.folder / "count"
        brief = (folder / "REFINE.md").read_text(encoding="utf-8")
        for expected in ("Count words", "scripts/step-1.py", "document", "count", "check-1.py"):
            self.assertIn(expected, brief)
        self.runner = folder / "scripts" / "run.py"
        self.assertIn("step-1.py", self._start(f"document={self.document}", blocked=True))
        self._progress(0)
        with self.assertRaises(ValueError):
            self.library.change("sync", saved)
        script = self.runner.with_name("step-1.py")
        script.write_bytes(COUNT.encode("utf-8"))
        self.assertEqual(self._next(), "4\n")
        extra = folder / "other.txt"
        extra.touch()
        with self.assertRaises(ValueError):
            self.library.change("sync", saved)
        extra.unlink()
        imported = self.library.change("sync", saved)
        self.assertFalse(imported["pending"])
        self.library.change("save", imported)
        self.assertEqual(script.read_text(encoding="utf-8"), COUNT)
        self.assertFalse((folder / "REFINE.md").exists())

    def test_only_current_instruction_and_requested_values_are_shown(self) -> None:
        self._copy({"name": "Reading notes", "steps": [
            {"title": "Choose a book", "instruction": "Ask for a book.", "output": "book"},
            {"python": "Count its chapters.", "inputs": ["book"]}, "Summarize."
        ]})
        self.assertFalse((self.copy / "references").exists())
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("chapters", entry)
        self.assertIn("scripts/run.py start", entry)
        first = self._start()
        self.assertIn("Choose a book", first)
        self.assertNotIn("chapters", first)
        second = self._next("book=Jane Eyre")
        self.assertIn("Write and run", second)
        self.assertIn('book = "Jane Eyre"', second)
        self.assertNotIn("Summarize.", second)
        self.assertIn("@result=", second)
        self.assertIn("@result=", self._next(blocked=True))
        third = self._next("@result=38 chapters")
        self.assertIn("Summarize.", third)
        self.assertIn("38 chapters", third)
        self.assertNotIn("Jane Eyre", third)
        self.assertEqual(self._next(), "DONE\n")

    def test_short_and_long_instructions_stay_in_toml(self) -> None:
        draft = self.library.change("create", {"name": "Trail note", "steps": ["Summarize the walk."]})
        folder = self.folder / "trail-note"
        self.assertEqual({p.name for p in folder.iterdir()}, {"SKILL.md", "skill.toml", "scripts"})
        self.assertNotIn("Summarize the walk.", (folder / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Summarize the walk.", (folder / "skill.toml").read_text(encoding="utf-8"))
        shutil.copytree(folder, self.folder / "copy")
        self.assertEqual(self.library.browse(self.location)["external"], ["copy"])
        self.library.change("save", dict(draft, steps=["Long instruction. " * 90]))
        self.assertIn("Long instruction", (folder / "skill.toml").read_text(encoding="utf-8"))
        self.assertNotIn("Long instruction", (folder / "SKILL.md").read_text(encoding="utf-8"))

    def test_previous_single_step_install_upgrades_without_replacing_external_edits(self) -> None:
        old = {"name": "Notes", "description": "Take notes", "steps": ["Ask for notes."]}
        folder = self.folder / "notes"
        (folder / "references").mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            '---\nname: "notes"\ndescription: "Take notes"\n---\n\n'
            "Read [step 1](references/step-1.md) and follow it.\n"
            "Open only the current step. Wait for required answers and resolve failures before following the next link.\n"
            "Resolve each link relative to the file containing it.\n", encoding="utf-8", newline="\n"
        )
        legacy = dict(old, installed=dict(old, slug="notes"), id="old", revision="one", index=None, project=self.location)
        self.library.file.write_text(json.dumps({"skills": [legacy]}), encoding="utf-8")
        reopened = Library(self.profile)
        step = folder / "references/step-1.md"
        step.write_text("Keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "external"):
            reopened.change("save", {"id": "old", "revision": "one"})
        self.assertEqual(step.read_text(encoding="utf-8"), "Keep")
        step.write_text("Ask for notes.\n\n---\n\nThis is the final step.\n", encoding="utf-8", newline="\n")
        reopened.change("save", {"id": "old", "revision": "one"})
        self.assertFalse(step.exists())
        self.assertIn("Ask for notes.", (folder / "skill.toml").read_text(encoding="utf-8"))

    def test_unfinished_draft_round_trips_but_cannot_be_previewed_or_installed(self) -> None:
        steps: list[object] = ["", {"script": "print(", "verify": ""}]
        draft = self.library.change("create", {"name": "New skill", "draft": True, "steps": steps})
        reopened = Library(self.profile)
        self.assertEqual(reopened.change("inspect", draft)["steps"], steps)
        for action in ("start", "files", "save"):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "Step 1"):
                reopened.change(action, draft)
        with self.assertRaisesRegex(ValueError, "Step 2"):
            reopened.change("save", dict(draft, steps=["Read", steps[1]]))
        self.assertEqual(list(self.folder.iterdir()), [])
        reopened.change("save", dict(draft, steps=["Read", "Report"]))
        self.assertTrue((self.folder / "new-skill/SKILL.md").exists())

    def test_local_paths_follow_the_skill_folder_and_explicit_values_win(self) -> None:
        self._copy({"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})
        guide = (self.copy / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("scripts/run.py config", guide)
        saved: dict[str, object] = json.loads(self._command(self.runner, "config", f"document={self.document}"))
        self.assertEqual(saved["paths"], {"document": str(self.document)})
        self.assertEqual(saved["missing"], [])
        self.assertTrue(Path(str(saved["file"])).is_relative_to(self.base / "TeddyPath" / "paths"))
        self.assertEqual(self._start(), "4\n")
        other = self.base / "short.txt"
        other.write_text("one", encoding="utf-8")
        self.assertEqual(self._command(self.runner, "start", f"document={other}"), "1\n")
        self.assertIn("Expected", self._command(self.runner, "config", "unknown=bad", blocked=True))
        self.assertEqual(json.loads(self._command(self.runner, "config")), saved)
        clone = shutil.copytree(self.copy, self.base / "Copy")
        self.assertIn("document", self._command(clone / "scripts/run.py", "start", blocked=True))
        self._command(self.runner, "config", "--clear")
        self.assertIn("document", self._command(self.runner, "start", blocked=True))

    def test_single_script_returns_only_the_template(self) -> None:
        self._copy({"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})
        entry = (self.copy / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('scripts/run.py start "document=<value>"', entry)
        self.assertIn("stdout exactly", entry)
        self.assertEqual(self._start(f"document={self.document}"), "4\n")
        self.assertNotIn(str(self.base), entry)
        self.assertEqual({p.name for p in self.copy.rglob("*") if p.is_file()}, {"SKILL.md", "step-1.py", "skill.toml", "run.py"})
        script = self.copy / "scripts/step-1.py"
        self.assertEqual(script.read_text(encoding="utf-8"), COUNT)
        self.assertEqual(self._command(script, str(self.document)), "4\n")

    def test_agent_can_call_an_ordinary_script_between_instructions(self) -> None:
        self._copy({"name": "Book review", "steps": [
            {"instruction": "Ask for the book.", "output": "book"},
            {"script": COUNT, "inputs": ["book"], "output": "length"},
            {"instruction": "Report the length.", "inputs": ["length"]}
        ]})
        first = self._start()
        self.assertIn("Ask for the book.", first)
        self.assertTrue(first.rstrip().endswith(f'next "{self.run_dir}" "book=<value>"'))
        text = self._next(f"book={self.document}")
        self.assertIn("Report the length.", text)
        self.assertIn('length = "4"', text)
        self.assertNotIn("step-2.py", text)
        self.assertNotIn(str(self.document), text)
        self.assertTrue(text.rstrip().endswith(f'next "{self.run_dir}"'))
        self.assertEqual(self._next(), "DONE\n")

    def test_fixed_template_preserves_stdout_bytes_after_verification(self) -> None:
        source = "import sys\nsys.stdout.buffer.write(b'  A\\r\\nB\\n\\n  ')"
        self._copy({"name": "Template", "steps": [{"script": source, "verify": "pass"}]})
        process = subprocess.run([sys.executable, "-I", "-S", "-B", str(self.runner), "start",
                                  "--directory", str(self.run_dir)], cwd=self.base, capture_output=True, timeout=10)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(process.stdout, b"  A\r\nB\n\n  ")
        self.assertEqual(process.stderr, b"")

    def test_bound_results_skip_unrelated_steps(self) -> None:
        self._copy({"name": "Route", "steps": [
            {"instruction": "Collect text", "output": "text"},
            "Choose a style",
            {"instruction": "Rewrite", "inputs": ["text"]},
        ]})
        self._start()
        middle = self._next("text=private sentence")
        self.assertNotIn("private sentence", middle)
        self.assertNotIn("Rewrite", middle)
        self.assertIn("private sentence", self._next())

    def test_mixed_template_keeps_source_as_data_and_final_output_exact(self) -> None:
        prompt = 'Pick a name.\nPreserve """quotes""" and \\n.'
        source = 'import sys\nprint(sys.argv[1], end="")\n'
        self._copy({"name": "Greeting", "steps": [
            {"instruction": prompt, "output": "name"},
            {"script": source, "inputs": ["name"]},
        ]})
        config = tomllib.loads((self.copy / "skill.toml").read_text(encoding="utf-8"))
        self.assertEqual(config["steps"][0]["instruction"], prompt)
        self.assertEqual(config["steps"][1]["source"], source)
        self.assertIn("stdout exactly", (self.copy / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn(prompt, self._start())
        self.assertEqual(self._next("name=  Zoë  "), "  Zoë  ")

    def test_unnamed_answer_is_checked_before_handoff(self) -> None:
        self._copy({"name": "Review", "steps": [
            {"instruction": "Find a document", "verify": FILE_CHECK}, "Summarize the document.",
        ]})
        self.assertIn("@result=", self._start())
        self.assertIn("Missing file", self._next("@result=missing", blocked=True))
        self._progress(0)
        self.assertIn("Summarize", self._next(f"@result={self.document}"))

    def test_chained_scripts_run_once_from_an_unrelated_directory(self) -> None:
        self._copy(self.data)
        before = {p: p.read_bytes() for p in self.copy.rglob("*") if p.is_file()}
        self.assertIn("document", self._start("title=Notes", blocked=True))
        self.assertFalse(self.state.exists())
        self.assertEqual("4 words in Café = Notes\n", self._start(f"document={self.document}", "title=Café = Notes"))
        self.assertEqual(self._progress(2)["summary"], "4 words in Café = Notes")
        self.assertEqual(self._next(), "DONE\n")
        self.assertIn("exists", self._start(f"document={self.document}", "title=test", blocked=True).lower())
        self.assertEqual(before, {p: p.read_bytes() for p in self.copy.rglob("*") if p.is_file()})
        self.assertEqual(self.document.read_text(encoding="utf-8"), "one\ntwo three 🍐")

    def test_execution_failure_skips_check_and_accepts_corrected_input(self) -> None:
        self._copy(self.data)
        check = self.copy / "scripts/check-1.py"
        check.write_text('from pathlib import Path\nPath("checked").touch()\n', encoding="utf-8")
        failure = self._start("document=missing.txt", "title=Notes", blocked=True)
        self.assertIn("Choose a text file", failure)
        self.assertIn('document=<value>', failure)
        self.assertNotIn('title=<value>', failure)
        self.assertNotIn("count", self._progress(0))
        self.assertFalse((self.base / "checked").exists())
        self.assertIn("4 words in Notes", self._next(f"document={self.document}"))
        self.assertTrue((self.base / "checked").exists())

    def test_check_failure_missing_files_and_retry_never_skip(self) -> None:
        self._copy(self.data)
        check = self.copy / "scripts/check-1.py"
        check.unlink()
        self.assertIn("check-1.py", self._start(f"document={self.document}", "title=Notes", blocked=True))
        self.assertNotIn("count", self._progress(0))
        check.write_text('import sys\nsys.exit("Wrong count")\n', encoding="utf-8")
        self.assertIn("Wrong count", self._next(blocked=True))
        self.assertNotIn("count", self._progress(0))
        check.write_text(POSITIVE, encoding="utf-8")
        script = self.copy / "scripts/step-2.py"
        script.unlink()
        self.assertIn("step-2.py", self._next(blocked=True))
        self.assertEqual(self._progress(1)["count"], "4")
        self.assertIn("earlier input", self._next("document=other", blocked=True))
        script.write_text(FORMAT, encoding="utf-8")
        (self.copy / "scripts/step-1.py").unlink()
        self.assertIn("4 words in Notes", self._next())

    def test_model_answer_is_checked_before_scripts_and_handed_off(self) -> None:
        prompt = 'Choose a "document" 🍐.\nUse an absolute path.'
        self._copy({"name": "Word report", "steps": [
            {"instruction": prompt, "output": "path", "verify": FILE_CHECK},
            {"script": COUNT, "inputs": ["path"], "output": "words"},
            {"instruction": "Explain the result.", "inputs": ["words"]}
        ]})
        first = self._start()
        self.assertIn(prompt, first)
        self.assertNotIn("Explain", first)
        self.assertIn("path=", self._next(blocked=True))
        self.assertIn("Missing file", self._next("path=missing", blocked=True))
        self.assertEqual(self._progress(0), {})
        output = self._next(f"path={self.document}")
        self.assertIn("Explain", output)
        self.assertIn('words = "4"', output)
        self.assertNotIn(str(self.document), output)
        self.assertEqual(self._next(), "DONE\n")

    def test_checked_result_without_a_name_is_visible_to_the_following_agent(self) -> None:
        self._copy({"name": "Count", "steps": [
            {"script": COUNT, "inputs": ["source"], "verify": POSITIVE}, "Explain the count."
        ]})
        output = self._start(f"source={self.document}")
        self.assertIn("Explain the count.", output)
        self.assertIn('Previous result = "4"', output)
        self.assertEqual(self._next(), "DONE\n")

    def test_second_run_is_independent_and_empty_required_output_stays_pending(self) -> None:
        self._copy({"name": "Notes", "steps": [
            {"instruction": "Collect the notes.", "output": "notes"},
            {"script": "pass", "inputs": ["notes"], "output": "result", "verify": "pass"}
        ]})
        self._start()
        other = self.base / "second"
        other.mkdir()
        self._command(self.runner, "start", "--directory", str(other))
        self.assertIn("Expected a value", self._next("notes=Walked home", blocked=True))
        self.assertEqual(self._progress(1), {"notes": "Walked home"})
        self.assertEqual(json.loads((other / "state.json").read_bytes())["values"], {})
        (self.copy / "scripts/step-2.py").write_text("import sys\nprint(sys.argv[1])\n", encoding="utf-8")
        self.assertIn("Walked home", self._next())
        self.assertIn("Saw a robin", self._command(self.runner, "next", str(other), "notes=Saw a robin"))

    def test_linked_subfolder_is_not_discovered_or_overwritten(self) -> None:
        saved = self.library.change("create", self.data)
        root = self.folder / "count-words"
        scripts = root / "scripts"
        moved = self.base / "elsewhere"
        scripts.rename(moved)
        try:
            scripts.symlink_to(moved, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(Library(self.base / "other").browse(self.location)["external"], [])
        with self.assertRaisesRegex(ValueError, "external"):
            self.library.change("save", saved)
        self.assertEqual((moved / "step-1.py").read_text(encoding="utf-8"), COUNT)

    def test_invalid_state_and_escaped_script_are_blocked(self) -> None:
        self._copy(self.data)
        toml = self.copy / "skill.toml"
        config = toml.read_text(encoding="utf-8")
        (self.base / "outside.py").write_text('from pathlib import Path\nPath("ran").touch()', encoding="utf-8")
        toml.write_text(config.replace("scripts/step-1.py", "../outside.py"), encoding="utf-8")
        self.assertIn("script", self._start("document=a", "title=b", blocked=True))
        self.assertFalse((self.base / "ran").exists())
        self._progress(0)
        toml.write_text(config, encoding="utf-8")
        self.assertIn("different plan", self._next(blocked=True))
        self.state.write_text("null", encoding="utf-8")
        self._next(blocked=True)
        self.assertIn("outside", self._command(self.runner, "start", "--directory", str(self.copy),
                                                "document=a", "title=b", blocked=True))
        self.assertFalse((self.copy / "state.json").exists())

    def test_preview_files_equal_save_and_layout_is_private(self) -> None:
        layout = [{"x": 410, "y": -15}, {"x": -31, "y": 100}]
        draft = self.library.change("create", dict(self.data, preview=True, layout=layout))
        result = self.library.change("files", draft)
        contents = result["contents"]
        assert isinstance(contents, dict)
        self.assertEqual(list(self.folder.iterdir()), [])
        saved = self.library.change("save", draft)
        installed = self.folder / "count-words"
        self.assertEqual({str(p.relative_to(installed).as_posix()): p.read_text(encoding="utf-8")
                          for p in installed.rglob("*") if p.is_file()}, contents)
        order = tomllib.loads(contents["skill.toml"])["steps"]
        self.assertEqual(order[0]["source"], COUNT)
        self.assertEqual(order[0]["check_source"], POSITIVE)
        self.assertEqual([s["execute"] for s in order], ["scripts/step-1.py", "scripts/step-2.py"])
        moved = self.library.change("layout", dict(saved, layout=layout[::-1], steps=["Ignored"]))
        reopened = Library(self.profile)
        latest = reopened.change("inspect", dict(moved, since=moved["revision"]))
        self.assertEqual(latest, {"revision": moved["revision"]})
        self.assertEqual(reopened.change("inspect", dict(saved, since=saved["revision"])), moved)
        self.assertEqual(reopened.change("inspect", moved)["layout"], layout[::-1])
        self.assertEqual(reopened.change("files", moved), result)
        self.assertFalse(moved["pending"])
        with self.assertRaisesRegex(ValueError, "changed"):
            reopened.change("layout", saved)
        for invalid in ([], [{}, {}], [{"x": True, "y": 1}] * 2, [{"x": float("inf"), "y": 0}] * 2):
            with self.subTest(layout=invalid), self.assertRaises(ValueError):
                reopened.change("layout", dict(moved, layout=invalid))

    def test_two_sessions_cannot_both_publish_against_the_same_snapshot(self) -> None:
        ready = Barrier(2, timeout=10)

        def attempt(name: str) -> bool:
            session = Library(self.profile)
            ready.wait()
            try:
                session.change("create", {"name": name, "steps": ["Summarize."]})
            except ValueError as error:
                self.assertRegex(str(error), "lock the library|another session")
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            winners = sum(pool.map(attempt, ["First", "Second"]))
        self.assertEqual(winners, 1)
        saved = Library(self.profile).skills
        self.assertEqual(len(saved), 1)
        self.assertEqual(list(self.folder.iterdir()), [self.folder / saved[0]["name"].lower()])

    def test_export_once_keeps_library_selection_and_refuses_collisions(self) -> None:
        portable = self.base / "Portable"
        portable.mkdir()
        saved = self.library.change("create", self.data)
        export = self.library.change("save", dict(saved, export=f"folder:{portable}", description="A copy"))
        self.assertEqual(self.library.saved_location(), self.location)
        self.assertIn("A copy", (portable / "count-words/SKILL.md").read_text(encoding="utf-8"))
        self.assertNotIn("A copy", (self.folder / "count-words/SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue(export["pending"])
        with self.assertRaisesRegex(ValueError, "exists"):
            self.library.change("save", dict(export, export=f"folder:{portable}"))
        self.assertEqual(self.library.browse(f"folder:{portable}")["external"], ["count-words"])
        with self.assertRaisesRegex(ValueError, "folder name"):
            self.library.change("save", dict(export, name="Different", preview=True))

    def test_script_and_extra_files_are_protected_and_draft_failure_rolls_back(self) -> None:
        saved = self.library.change("create", self.data)
        root = self.folder / "count-words"
        before = {f: f.read_bytes() for f in root.rglob("*") if f.is_file()}
        replacement = dict(saved, steps=["New instruction"])
        with patch("teddypath.library._write", side_effect=OSError("Disk full")), self.assertRaises(OSError):
            self.library.change("save", replacement)
        self.assertEqual({f: f.read_bytes() for f in root.rglob("*") if f.is_file()}, before)
        for path in [root / "extra.txt", root / "scripts/extra.py", root / "scripts/step-1.py", root / "skill.toml"]:
            path.write_text("Keep this", encoding="utf-8")
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "external"):
                self.library.change("save", replacement)
            self.assertEqual(path.read_text(encoding="utf-8"), "Keep this")
            if path in before:
                path.write_bytes(before[path])
                continue
            path.unlink()
        self.library.change("save", replacement)
        self.assertEqual(list((root / "scripts").iterdir()), [root / "scripts/run.py"])
        self.assertIn("New instruction", (root / "skill.toml").read_text(encoding="utf-8"))
        self.assertNotIn("New instruction", (root / "SKILL.md").read_text(encoding="utf-8"))

    def test_editor_validates_before_writing_or_running_any_code(self) -> None:
        editor = Editor(self.profile)
        marker = self.base / "script started"
        source = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
        cases = [
            ([{"script": "def broken("}], "script"),
            ([{"script": "import scripts.local_helper"}], "script"),
            ([{"script": source, "verify": "from . import helper"}], "verify"),
            ([{"script": "type Alias = str"}], "script"),
            ([{"script": source, "verify": "   "}], "verify"),
            ([{"instruction": "Ask", "output": "bad name"}], "output"),
            ([{"script": source, "inputs": ["x", "x"]}], "inputs"),
            ([{"script": source, "inputs": ["x"]}, {"instruction": "Do", "output": "x"}], "inputs"),
            ([{"script": source, "output": "x"}, {"script": source, "output": "x"}], "output")
        ]
        for steps, field in cases:
            data: dict[str, object] = {"name": "Notes", "steps": steps}
            result = editor.request("POST", "/plan", data)
            assert isinstance(result, dict)
            self.assertEqual(result["field"], field)
            for preview in (True, False):
                with self.assertRaises(ValueError):
                    self.library.change("create", dict(data, preview=preview))
        self.assertFalse(self.library.file.exists())
        self.assertEqual(list(self.folder.iterdir()), [])
        self.library.change("create", {"name": "Notes", "steps": [{"script": source, "verify": source}]})
        self.assertFalse(marker.exists())


if __name__ == "__main__":
    unittest.main()
