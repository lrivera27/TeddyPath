"""A section changes where the files live, never which operations a run performs."""
import errno
import json
from pathlib import Path
import tomllib
from typing import Final

from teddypath.runner import SuiteReport
from teddypath.skills.definition import Fields

from .fixture import SkillRun, StandaloneSkill, folder_bytes, label_steps, label_suite


ERROR_PRIVILEGE_NOT_HELD: Final = 1314


class SectionFilesTests(StandaloneSkill):
    def _ids(self, folder: Path) -> list[str]:
        steps: list[dict[str, str]] = tomllib.loads((folder / "skill.toml").read_text(encoding="utf-8"))["steps"]
        return [step["id"] for step in steps]

    def _redirect(self, section: Path) -> None:
        elsewhere = self.base / "Redirected"
        section.rename(elsewhere)
        try:
            section.symlink_to(elsewhere, target_is_directory=True)
        except OSError as error:
            unavailable = error.errno in (errno.EPERM, errno.EACCES, errno.ENOSYS, errno.ENOTSUP)
            if unavailable or getattr(error, "winerror", None) == ERROR_PRIVILEGE_NOT_HELD:
                self.skipTest(str(error))
            raise

    def test_sections_with_similar_or_non_latin_names_have_distinct_portable_paths(self) -> None:
        # Arrange
        sut = self._copy({"name": "Local notes", "steps": [
            {"section": {"name": "Café", "count": 1}, "script": "print('morning')"},
            {"section": {"name": "../Cafe!", "count": 1}, "script": "print('noon')"},
            {"section": {"name": "夕方", "count": 1}, "script": "print('evening')"},
        ]})
        files = folder_bytes(self.copy)

        # Act
        result = sut.start()

        # Assert
        self.assertEqual(self._stdout(result), "evening\n")
        self.assertEqual(files["scripts/01-cafe/step-1.py"], b"print('morning')")
        self.assertEqual(files["scripts/02-cafe/step-2.py"], b"print('noon')")
        self.assertEqual(files["scripts/03-section/step-3.py"], b"print('evening')")

    def test_grouping_keeps_global_ids_and_finishes_in_one_call_after_copy(self) -> None:
        # Arrange
        previous = self.library.change("create", {"name": "Flat", "steps": label_steps(False)})
        flat = Path(str(previous["destination"]))
        ids = self._ids(flat)
        directory = self.base / "Previous run"
        directory.mkdir()
        original = self._stdout(SkillRun(self.base, flat, directory).start("label=morning   walk"))
        sut = self._copy({"name": "Grouped", "steps": label_steps(True)})

        # Act
        result = sut.start("label=morning   walk")

        # Assert
        self.assertEqual(self._stdout(result), original)
        self.assertEqual(result.stdout, b"[MORNING WALK]  ")
        self.assertEqual(self._ids(self.copy), ids)
        self.assertEqual(ids, ["read", "normalize", "validate", "report"])
        self.assertEqual(self._progress(4)["clean"], "MORNING WALK")
        self.assertEqual(set(folder_bytes(self.copy)), {
            "SKILL.md", "skill.toml", "scripts/run.py", "scripts/launch.py",
            "scripts/shared/__init__.py", "scripts/shared/labels.py",
            "scripts/step-1.py", "scripts/step-4.py", "scripts/02-format/GUIDE.md", "scripts/02-format/step-2.py",
            "scripts/03-quality/GUIDE.md", "scripts/03-quality/step-3.py", "scripts/03-quality/check-3.py",
        })

    def test_copied_runner_stages_real_files_and_the_verifier_in_an_offline_suite(self) -> None:
        # Arrange
        sut = self._copy({"name": "Grouped", "steps": label_steps(True)})
        file = self.base / "Labels.json"
        file.write_text(json.dumps(label_suite()), encoding="utf-8")
        before = folder_bytes(self.copy)

        # Act
        report: SuiteReport = json.loads(self._stdout(sut.command("mock", str(file), "--allow-real")))

        # Assert
        self.assertTrue(report["passed"], report)
        case = report["tests"][0]["result"]
        assert "trace" in case
        self.assertEqual(case["trace"][2]["inputs"], {"clean": "MORNING WALK"})
        self.assertTrue(case["trace"][2]["real_check"])
        self.assertEqual(folder_bytes(self.copy), before)

    def test_missing_section_check_blocks_its_card_until_the_right_file_is_restored(self) -> None:
        # Arrange
        sut = self._copy({"name": "Grouped", "steps": label_steps(True)})
        check = self.copy / "scripts/03-quality/check-3.py"
        wrong = self.copy / "scripts/check-3.py"
        check.rename(wrong)

        # Act
        error = self._blocked(sut.start("label=morning   walk"))
        pending = self._progress(2)
        wrong.rename(check)
        retried = sut.next()

        # Assert
        self.assertIn("scripts/03-quality/check-3.py", error)
        self.assertEqual(pending["clean"], "MORNING WALK")
        self.assertNotIn("checked", pending)
        self.assertEqual(self._stdout(retried), "[MORNING WALK]  ")

    def test_pending_run_survives_grouping_and_ungrouping_the_same_script_and_check(self) -> None:
        # Arrange
        flat: list[Fields] = [
            {"instruction": "Choose a label.", "output": "label"},
            {"inputs": ["label"], "script": "import sys\nprint(sys.argv[1].upper())", "output": "formatted",
             "verify": "import sys\nassert sys.stdin.read().isupper()"},
            {"inputs": ["formatted"], "instruction": "Return the result."},
        ]
        saved = self.library.change("create", {"name": "Confirm", "steps": flat})
        scope = [flat[0], dict(flat[1], section={"name": "Details", "count": 1}), flat[2]]
        sut = SkillRun(self.base, self.folder / "confirm", self.run_dir)
        self._stdout(sut.start())

        # Act
        grouped = self.library.change("save", dict(saved, steps=scope))
        next_prompt = self._stdout(sut.next("label=sky"))
        self.library.change("save", dict(grouped, steps=flat))
        finished = self._stdout(sut.next())

        # Assert
        self.assertIn('formatted = "SKY"', next_prompt)
        self.assertEqual(finished.strip(), "DONE")
        self.assertEqual(self._progress(3)["formatted"], "SKY")

    def test_a_linked_section_cannot_redirect_execution_to_another_folder(self) -> None:
        # Arrange
        sut = self._copy({"name": "Grouped", "steps": label_steps(True)})
        self._redirect(self.copy / "scripts/02-format")

        # Act
        result = sut.start("label=morning   walk")

        # Assert
        self.assertIn("scripts/02-format/step-2.py", self._blocked(result))
        self.assertNotIn("clean", self._progress(1))
