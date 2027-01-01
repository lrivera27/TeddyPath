import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from typing import Final
import unittest

ROOT: Final = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from teddypath.library import Library
from teddypath.runner import SuiteReport
from tests.skills.fixture import label_steps


class AuthorTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.folder = self.base / "My skills"
        self.folder.mkdir()
        self.profile = self.base / "TeddyPath"
        self.entry = ["-m", "teddypath"]
        self._env = dict(os.environ, LOCALAPPDATA=temp.name, TEMP=temp.name, TMP=temp.name, PATH="")

    def sut(self, *args: str, fails: bool = False) -> dict[str, object]:
        result = subprocess.run(
            [sys.executable, "-S", "-B", *self.entry, *args], cwd=ROOT,
            env=self._env, timeout=15, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, int(fails), result.stderr)
        payload: dict[str, object] = json.loads(result.stderr if fails else result.stdout)
        return payload

    def test_empty_profile_has_no_selected_library(self) -> None:
        # Arrange
        config = self.sut("config")

        # Act
        error = self.sut("list", fails=True)

        # Assert
        self.assertIsNone(config["root"])
        self.assertIn("configure", str(error))

    def test_configure_reports_local_settings(self) -> None:
        # Arrange
        folder = str(self.folder)

        # Act
        self.sut("configure", folder)

        # Assert
        self.assertEqual(self.sut("config"), {
            "file": str(self.profile / "config.json"), "root": folder, "paths": str(self.profile / "paths")
        })

    def test_rejected_edits_leave_the_draft_and_installed_files_intact(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        self.sut("create", "Read notes", "--description", "Review notes", "--step", "Read café")
        target = self.folder / "read-notes" / "skill.toml"
        original = target.read_bytes()
        library = Library(self.profile)
        before = library.file.read_bytes()

        # Act
        self._reject_edits()

        # Assert
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(library.file.read_bytes(), before)

    def _reject_edits(self) -> None:
        for command, name, step in (("create", "READ NOTES", "Duplicate"), ("append", "Missing", "Oops"),
                                    ("append", "Read notes", " ")):
            with self.subTest(command=command, name=name):
                self.assertIn("error", self.sut(command, name, "--step", step, fails=True))

    def test_retry_extends_the_same_board_after_reselecting_the_folder(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        created = self.sut("create", "Read notes", "--description", "Review notes", "--step", "Read café")
        target = self.folder / "read-notes" / "skill.toml"
        library = Library(self.profile)
        library.change("layout", {**created, "layout": [{"x": 25, "y": 50, "outgoing": "top"}]})
        self.sut("append", "Read notes", "--step", " ", fails=True)
        self.sut("configure", str(self.folder / ".." / self.folder.name))

        # Act
        saved = self.sut("append", "read notes", "--step", "Summarize", "--step", "Report")

        # Assert
        self.assertEqual(saved["id"], created["id"])
        self.assertEqual(saved["count"], 3)
        plan = tomllib.loads(target.read_text(encoding="utf-8"))
        self.assertEqual([step["instruction"] for step in plan["steps"]], ["Read café", "Summarize", "Report"])
        skill = Library(self.profile).skills[0]
        self.assertEqual(skill["description"], "Review notes")
        self.assertEqual(skill["layout"][0]["outgoing"], "top")
        self.assertEqual(len(skill["history"]), 2)
        self.assertIn("Read notes", str(self.sut("list")))

    def test_create_rebuilds_both_sections_and_their_original_scripts_from_toml(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        board = Library(self.profile)
        board.change("create", {"name": "Labels", "steps": label_steps(True)})
        source = self.folder / "labels/skill.toml"
        sut = self.sut

        # Act
        created = sut("create", "Copy", "--steps-file", str(source))

        # Assert
        opened = Library(self.profile).change("inspect", created)
        self.assertEqual(opened["steps"], label_steps(True))
        self.assertTrue((self.folder / "copy/scripts/02-format/step-2.py").is_file())
        self.assertTrue((self.folder / "copy/scripts/03-quality/check-3.py").is_file())

    def test_append_positions_new_cards_after_the_section_on_the_main_board(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        board = Library(self.profile)
        board.change("create", {"name": "Note", "steps": [
            {"instruction": "Read", "section": {"name": "Review", "count": 2}}, "Edit"],
            "layout": [{"x": 0, "y": 0, "section": {"x": 550, "y": 12}}, {"x": 1900, "y": 800}]})

        # Act
        self.sut("append", "Note", "--step", "Report")

        # Assert
        layout = Library(self.profile).skills[0]["layout"]
        self.assertEqual(layout[0]["section"], {"x": 550, "y": 12})
        self.assertEqual(layout[1], {"x": 1900, "y": 800})
        self.assertEqual(layout[2], {"x": 886, "y": 12})

    def test_append_preserves_local_code_on_the_original_card(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        board = Library(self.profile)
        saved = board.change("create", {"name": "Receipt", "steps": [{"brief": "Write a receipt."}],
                                        "alternates": [{"script": "print('private draft')"}]})

        # Act
        self.sut("append", "Receipt", "--step", "Check the output")

        # Assert
        opened = Library(self.profile).change("inspect", saved)
        self.assertEqual(opened["alternates"], [{"script": "print('private draft')"}, {}])
        self.assertNotIn("private draft", (self.folder / "receipt/skill.toml").read_text(encoding="utf-8"))
        self.assertFalse((self.folder / "receipt/scripts/step-1.py").exists())

    def test_append_preserves_explicit_invocation_by_default(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        self.sut("create", "Deploy", "--step", "Review", "--no-model-invocable")
        policy = self.folder / "deploy/agents/openai.yaml"
        self.assertTrue(policy.exists())

        # Act
        self.sut("append", "Deploy", "--step", "Confirm")

        # Assert
        self.assertTrue(policy.exists())

    def test_append_can_reenable_automatic_selection(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        self.sut("create", "Deploy", "--step", "Review", "--no-model-invocable")
        policy = self.folder / "deploy/agents/openai.yaml"

        # Act
        self.sut("append", "Deploy", "--step", "Report", "--model-invocable")

        # Assert
        self.assertFalse(policy.exists())

    def test_portable_draft_and_structured_append(self) -> None:
        # Arrange
        app = self.base / "TeddyPath.pyzw"
        subprocess.run([sys.executable, "-I", "-S", "-B", str(ROOT / "build.py"), str(app)],
                       check=True, stdout=subprocess.DEVNULL)
        self.entry = ["-I", str(app), "skills"]
        self.sut("configure", str(self.folder))
        self.sut("create", "Review", "--step", "Read", "--draft")
        self.assertEqual(list(self.folder.iterdir()), [])
        path = self.base / "steps.json"
        path.write_text("[]", encoding="utf-8")
        self.assertIn("error", self.sut("append", "Review", "--steps-file", str(path), fails=True))
        source = "print('done')"
        path.write_text(json.dumps([{"script": source, "title": "Finish"}]), encoding="utf-8")

        # Act
        self.sut("append", "Review", "--steps-file", str(path))

        # Assert
        script = self.folder / "review" / "scripts" / "step-2.py"
        self.assertEqual(script.read_text(encoding="utf-8"), source)

    def test_external_modification_blocks_append(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        self.sut("create", "Review", "--step", "Read", "--draft")
        path = self.base / "steps.json"
        path.write_text(json.dumps([{"script": "print('done')", "title": "Finish"}]), encoding="utf-8")
        self.sut("append", "Review", "--steps-file", str(path))
        script = self.folder / "review" / "scripts" / "step-2.py"
        script.write_text("# external edit", encoding="utf-8")

        # Act
        rejected = self.sut("append", "Review", "--step", "Again", fails=True)

        # Assert
        self.assertIn("error", rejected)
        self.assertEqual(script.read_text(encoding="utf-8"), "# external edit")
        self.assertEqual(len(Library(self.profile).skills[0]["steps"]), 2)

    def test_builds_example_lists_first_and_looks_up_details_only_when_requested(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        example = ROOT / "examples/builds/steps.json"
        self.sut("create", "Builds", "--steps-file", str(example))
        run = self.base / "run"
        run.mkdir()
        sut = [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(self.folder / "builds/scripts/run.py")]
        start = subprocess.run([*sut, "start", "--directory", str(run)], cwd=self.base, env=self._env,
                               capture_output=True, encoding="utf-8", timeout=15, check=True)

        # Act
        result = subprocess.run([*sut, "tool", str(run), "build_details", "build_id=842"], cwd=self.base,
                                env=self._env, capture_output=True, encoding="utf-8", timeout=15, check=True)

        # Assert
        self.assertEqual(start.stdout, f"""Run directory: {run}

[2] Investigate builds

Answer the user's question using the available build information.

INPUTS
builds:
  #842 Windows
  #843 Linux

TOOLS
  build_details(build_id) — Get a build's current stage.
  refresh()               — Refresh running builds.

NEXT
  next
""")
        self.assertEqual(result.stdout, "Windows — Testing the installer. 38 of 50 checks passed so far.\n")

    def test_order_suite_exercises_both_real_files_without_any_order_files(self) -> None:
        # Arrange
        example = ROOT / "examples" / "orders"
        self.sut("configure", str(self.folder))
        self.sut("create", "Order totals", "--draft", "--script", str(example / "read_prices.py"),
                 "--input", "order_file", "--output", "prices")
        self.sut("append", "Order totals", "--script", str(example / "total.py"),
                 "--verify", str(example / "check_total.py"), "--input", "prices", "--output", "total")
        sut = self.folder / "order-totals" / "scripts" / "run.py"
        command = [sys.executable, "-I", "-S", "-B", str(sut), "mock",
                   "--allow-real", str(example / "orders.suite.json")]

        # Act
        result = subprocess.run(command, capture_output=True, env=self._env, cwd=self.base, timeout=15)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        report: SuiteReport = json.loads(result.stdout)
        self.assertEqual(report["passed_count"], 4)
        self.assertEqual(report["failed_count"], 0)
        self.assertFalse((self.profile / "runs").exists())

    def test_worktree_example_replays_offline_without_git_or_a_repository(self) -> None:
        # Arrange
        example = ROOT / "examples" / "worktree"
        self.sut("configure", str(self.folder))
        self.sut("create", "Start task", "--draft", "--script", str(example / "prepare.py"),
                 "--verify", str(example / "verify.py"), "--input", "repo", "--input", "branch",
                 "--input", "worktrees", "--output", "worktree")
        self.sut("append", "Start task", "--step", "Inspect the requested change in this worktree.",
                 "--input", "worktree")
        sut = self.folder / "start-task" / "scripts" / "run.py"
        command = [sys.executable, "-I", "-S", "-B", str(sut), "mock", str(example / "offline.mock.json")]

        # Act
        result = subprocess.run(command, capture_output=True, env=self._env, cwd=self.base, timeout=15)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["passed"])
        self.assertFalse((self.base / "sample-trees").exists())
        self.assertFalse((self.profile / "runs").exists())

    def test_script_check_gates_disclosure_and_retries_in_place(self) -> None:
        # Arrange
        self.sut("configure", str(self.folder))
        script = self.base / "prepare.py"
        check = self.base / "check.py"
        script.write_text("import sys\nprint(sys.argv[1])\n", encoding="utf-8")
        check.write_text("from pathlib import Path\nimport sys\n"
                         "if not Path(sys.stdin.read()).is_dir():\n    sys.exit('Missing directory')\n",
                         encoding="utf-8")
        self.sut("create", "Setup", "--script", str(script), "--verify", str(check),
                  "--input", "destination", "--output", "worktree")
        self.sut("append", "Setup", "--step", "Review changes", "--input", "worktree")
        self.sut("append", "Setup", "--step", "Write report")
        script.unlink()
        check.unlink()
        run = self.base / "run"
        run.mkdir()
        target = self.base / "new worktree"
        sut = [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(self.folder / "setup/scripts/run.py")]
        blocked = subprocess.run([*sut, "start", "--directory", str(run), f"destination={target}"],
                                 capture_output=True, encoding="utf-8", env=self._env, timeout=15)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("Missing directory", blocked.stderr)
        self.assertNotIn("Review changes", blocked.stdout + blocked.stderr)
        target.mkdir()

        # Act
        retry = subprocess.run([*sut, "next", str(run)], capture_output=True, encoding="utf-8", env=self._env, timeout=15, check=True)

        # Assert
        self.assertIn("Review changes", retry.stdout)
        self.assertIn("worktree = " + json.dumps(str(target), ensure_ascii=False), retry.stdout)
        self.assertNotIn("Write report", retry.stdout)
