"""Exercise the public demo entry point and its real copied scripts without a build service."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final
import unittest

from .fixture import SkillRun, folder_bytes


EXAMPLE: Final = Path(__file__).resolve().parents[2] / "examples/build-triage"


class BuildTriageTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Build triage test ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(EXAMPLE / "prepare.py")],
            cwd=self.base, env=dict(os.environ, LOCALAPPDATA=temp.name, TEMP=temp.name, TMP=temp.name, TMPDIR=temp.name,
                                    PATH=""), capture_output=True, encoding="utf-8", timeout=15, check=True,
        )
        self.root = Path(result.stdout.strip())
        self.assertTrue(self.root.is_relative_to(self.base.resolve()))
        self.assertFalse((self.base / "TeddyPath").exists())
        self.workspace = self.root / "workspace"
        self.skill = self.root / "build-triage"

    def _run(self, name: str = "first") -> SkillRun:
        directory = self.base / name
        directory.mkdir()
        return SkillRun(self.base, self.skill, directory)

    def _stdout(self, result: subprocess.CompletedProcess[bytes]) -> str:
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.decode("utf-8").replace("\r\n", "\n")

    def _start(self, run: SkillRun, number: str) -> str:
        return self._stdout(run.start(f"workspace={self.workspace}", f"build_id={number}"))

    def test_failure_review_keeps_the_evidence_and_replaces_the_available_tools(self) -> None:
        # Arrange
        sut = self._run()
        before = folder_bytes(self.skill)
        first = self._start(sut, "842")
        package = self._stdout(sut.tool("stage_log", "stage=package"))
        smoke = self._stdout(sut.tool("stage_log", "stage=smoke"))
        comparison = self._stdout(sut.tool("compare", "other_id=841"))
        self._stdout(sut.tool("keep_finding", "note=Smoke used the unversioned filename."))

        # Act
        handoff = self._stdout(sut.next())

        # Assert
        self.assertIn("stage_log(stage)", first)
        self.assertNotIn("save_handoff", first)
        self.assertIn("setup-2.4.exe", package)
        self.assertIn("setup.exe", smoke)
        self.assertIn("smoke=passed", comparison)
        self.assertIn("evidence:\n  #842 Windows · failed\n  Goal:", handoff)
        self.assertIn("Current finding: Smoke used the unversioned filename.", handoff)
        self.assertIn("save_handoff(note)", handoff)
        self.assertNotIn("stage_log", handoff)
        self.assertEqual(folder_bytes(self.skill), before)

    def test_running_build_offers_progress_instead_of_failure_tools(self) -> None:
        # Arrange
        sut = self._run()
        card = self._start(sut, "843")

        # Act
        jobs = self._stdout(sut.tool("job_status"))

        # Assert
        self.assertIn("job_status()", card)
        self.assertNotIn("stage_log", card)
        self.assertIn("package (running)", jobs)
        self.assertIn("smoke (queued)", jobs)

    def test_passing_build_can_finish_without_any_tool_or_workspace_write(self) -> None:
        # Arrange
        sut = self._run()
        before = folder_bytes(self.workspace)
        card = self._start(sut, "841")

        # Act
        result = self._stdout(sut.next())

        # Assert
        self.assertIn("[6] Summarize the build", card)
        self.assertEqual(result, "DONE\n")
        self.assertEqual(folder_bytes(self.workspace), before)

    def test_only_the_explicit_handoff_survives_for_the_next_run_of_that_build(self) -> None:
        # Arrange
        first = self._run()
        self._start(first, "842")
        self._stdout(first.tool("keep_finding", "note=private scratch"))
        self._stdout(first.next())
        self._stdout(first.tool("save_handoff", "note=Check the package manifest."))
        saved = self._stdout(first.tool("read_handoff"))
        self._stdout(first.next())
        other = self._start(self._run("unrelated"), "843")
        sut = self._run("again")

        # Act
        card = self._start(sut, "842")

        # Assert
        self.assertIn("Previous handoff: Check the package manifest.", card)
        self.assertNotIn("private scratch", card)
        self.assertNotIn("Check the package manifest.", other)
        self.assertEqual(saved, "Check the package manifest.\n")
        self.assertEqual((self.workspace / "build-842/handoff.txt").read_text(encoding="utf-8"), saved.strip())

    def test_existing_run_uses_its_snapshot_and_a_fresh_run_sees_a_catalog_edit(self) -> None:
        # Arrange
        sut = self._run()
        self._start(sut, "842")
        catalog = self.workspace / "builds.toml"
        updated = catalog.read_text(encoding="utf-8").replace("setup-2.4.exe", "setup-2.5.exe")
        catalog.write_text(updated, encoding="utf-8")
        fresh = self._start(self._run("new"), "842")

        # Act
        original = self._stdout(sut.tool("stage_log", "stage=package"))

        # Assert
        self.assertIn("setup-2.4.exe", original)
        self.assertIn("setup-2.5.exe", fresh)

    def test_invalid_build_can_be_corrected_without_leaving_a_handoff(self) -> None:
        # Arrange
        sut = self._run()
        invalid = sut.start(f"workspace={self.workspace}", "build_id=../842")

        # Act
        retried = self._stdout(sut.next("build_id=842"))

        # Assert
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn(b"numeric build ID", invalid.stderr)
        self.assertIn("[3] Diagnose the failure", retried)
        self.assertFalse((self.workspace / "build-842").exists())
