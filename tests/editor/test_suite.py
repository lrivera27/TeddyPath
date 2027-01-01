"""Editor test suites persist privately and real Python requires an approved saved snapshot."""
import json
from pathlib import Path
import time
from typing import cast

from teddypath.editor import Editor
from teddypath.runner import MockCase, MockReport, SuiteReport, TestSuite
from tests.skills.fixture import SkillLibrary, folder_bytes, label_steps, label_suite


def _complete(editor: Editor, data: dict[str, object]) -> object:
    current = editor.request("POST", "/mock/run", data)
    deadline = time.monotonic() + 8
    while isinstance(current, dict) and "job" in current and time.monotonic() < deadline:
        time.sleep(0.02)
        current = editor.request("POST", "/mock/status", {"job": current["job"]})
    return current


class SectionSuiteTests(SkillLibrary):
    def _reopen_and_run(self, saved: dict[str, object], names: list[str]) -> MockReport:
        editor = Editor(self.profile)
        self.addCleanup(editor.close)
        opened = editor.request("POST", "/mock/suite", saved)
        self.assertEqual(opened, {**self.version, **label_suite()})
        assert isinstance(opened, dict)
        data = dict(saved, mock=json.dumps({"tests": opened["tests"]}), approved=names)
        report = cast(SuiteReport, _complete(editor, data))
        self.assertTrue(report["passed"], report)
        test = report["tests"][0]["result"]
        assert "actual" in test
        return test

    def test_grouped_scripts_require_approval_of_their_actual_relative_paths(self) -> None:
        # Arrange
        saved = self.library.change("create", {"name": "Labels", "steps": label_steps(True)})
        old = ["scripts/check-3.py", "scripts/step-1.py", "scripts/step-2.py", "scripts/step-3.py", "scripts/step-4.py"]
        data = dict(saved, mock=json.dumps(label_suite()), approved=old)
        sut = Editor(self.profile)
        self.addCleanup(sut.close)

        # Act
        with self.assertRaises(ValueError) as error:
            sut.request("POST", "/mock/run", data)

        # Assert
        self.assertIn("confirm", str(error.exception))

    def test_grouping_and_ungrouping_preserve_the_saved_real_suite_and_its_exact_trace(self) -> None:
        # Arrange
        flat = self.library.change("create", {"name": "Labels", "steps": label_steps(False)})
        before = folder_bytes(self.folder)
        editor = Editor(self.profile)
        data = dict(flat, mock=json.dumps(label_suite()), version="")
        self.version = cast(dict[str, str], editor.request("POST", "/mock/store", data))
        editor.close()
        names = ["scripts/check-3.py", "scripts/step-1.py", "scripts/step-2.py", "scripts/step-3.py", "scripts/step-4.py"]
        original = self._reopen_and_run(flat, names)
        sut = self.library

        # Act
        grouped = sut.change("save", dict(flat, steps=label_steps(True)))
        middle = self._reopen_and_run(grouped, [
            "scripts/02-format/step-2.py", "scripts/03-quality/check-3.py", "scripts/03-quality/step-3.py",
            "scripts/step-1.py", "scripts/step-4.py",
        ])
        installed = folder_bytes(self.folder)
        restored = sut.change("save", dict(grouped, steps=label_steps(False)))
        result = self._reopen_and_run(restored, names)

        # Assert
        self.assertEqual(middle, original)
        self.assertEqual(result, original)
        self.assertEqual(middle["actual"]["path"], ["read", "normalize", "validate", "report"])
        self.assertEqual(len(middle["actual"]["calls"]), 4)
        self.assertEqual(middle["trace"][2]["stdin"], "MORNING WALK")
        self.assertTrue(middle["trace"][2]["real_check"])
        self.assertEqual(middle["actual"]["stdout"], "[MORNING WALK]  ")
        self.assertNotIn(b"Private label test", b"".join(installed.values()))
        self.assertEqual(folder_bytes(self.folder), before)


class OrderSuiteTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        orders = Path(__file__).resolve().parents[2] / "examples/orders"
        self.first: dict[str, object] = {
            "script": (orders / "read_prices.py").read_text(encoding="utf-8"),
            "inputs": ["order_file"], "output": "prices",
        }
        self.last: dict[str, object] = {
            "script": (orders / "total.py").read_text(encoding="utf-8"),
            "verify": (orders / "check_total.py").read_text(encoding="utf-8"),
            "inputs": ["prices"], "output": "total",
        }
        self.saved = self.library.change("create", {"name": "Order totals", "steps": [self.first, self.last]})
        self.suite = (orders / "orders.suite.json").read_text(encoding="utf-8")
        editor = Editor(self.profile)
        data = dict(self.saved, mock=self.suite, version="")
        self.version = cast(dict[str, str], editor.request("POST", "/mock/store", data))
        editor.close()

    def test_reopened_flat_orders_keep_their_existing_suite_and_card_keys(self) -> None:
        # Arrange
        sut = Editor(self.profile)
        self.addCleanup(sut.close)
        before = self.library.file.read_bytes()

        # Act
        opened = sut.request("POST", "/mock/suite", self.saved)

        # Assert
        self.assertEqual(opened, {**self.version, **json.loads(self.suite)})
        self.assertEqual(self.library.file.read_bytes(), before)

    def test_grouping_the_same_cards_preserves_tests_without_exporting_them(self) -> None:
        # Arrange
        target = self.base / "Export"
        target.mkdir()
        first = dict(self.first, section={"name": "Calculate", "count": 2})
        draft = dict(self.saved, steps=[first, self.last], export=f"folder:{target}")
        sut = self.library

        # Act
        exported = sut.change("save", draft)

        # Assert
        editor = Editor(self.profile)
        self.addCleanup(editor.close)
        opened = editor.request("POST", "/mock/suite", exported)
        self.assertEqual(opened, {**self.version, **json.loads(self.suite)})
        files = folder_bytes(target)
        self.assertEqual(set(files), {
            "order-totals/SKILL.md", "order-totals/skill.toml", "order-totals/scripts/run.py",
            "order-totals/scripts/01-calculate/GUIDE.md", "order-totals/scripts/01-calculate/step-1.py",
            "order-totals/scripts/01-calculate/step-2.py", "order-totals/scripts/01-calculate/check-2.py",
        })
        self.assertNotIn(b"Reject a negative total", b"".join(files.values()))


class SuiteEditorTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.sut = Editor(self.profile)
        self.addCleanup(self.sut.close)
        self.script = "import sys\nprint(sys.argv[1].upper(), end='')"
        self.skill: dict[str, object] = {
            "name": "Format", "steps": [{"script": self.script, "inputs": ["value"]}],
        }
        self.first: MockCase = {"inputs": {"value": "tea"}, "steps": {"1": [{"script": "real"}]}}
        self.second: MockCase = {"inputs": {"value": "milk"}, "steps": {"1": [{"stdout": "mock"}]}}
        self.suite: TestSuite = {"tests": [{"name": "Uppercase", "case": self.first},
                                          {"name": "Sample", "case": self.second}]}
        self.saved = self.library.change("create", dict(self.skill, draft=True))

    def _store(self, version: str = "") -> dict[str, str]:
        data = dict(self.saved, mock=json.dumps(self.suite), version=version)
        return cast(dict[str, str], self.sut.request("POST", "/mock/store", data))

    def _run(self, data: dict[str, object]) -> MockReport:
        return cast(MockReport, _complete(self.sut, data))

    def test_reopening_the_editor_lists_both_tests_without_changing_the_draft(self) -> None:
        # Arrange
        before = self.library.file.read_bytes()
        version = self._store()
        sut = Editor(self.profile)

        # Act
        result = sut.request("POST", "/mock/suite", self.saved)

        # Assert
        self.assertEqual(result, {**version, **self.suite})
        self.assertEqual(self.library.file.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_publishing_preserves_private_tests_without_shipping_them(self) -> None:
        # Arrange
        version = self._store()
        published = self.library.change("save", self.saved)

        # Act
        result = self.sut.request("POST", "/mock/suite", published)

        # Assert
        self.assertEqual(result, {**version, **self.suite})
        self.assertNotIn(b"Uppercase", b"".join(folder_bytes(self.folder).values()))

    def test_other_skills_have_their_own_suite(self) -> None:
        # Arrange
        self._store()
        other = self.library.change("create", dict(self.skill, name="Another", draft=True))

        # Act
        result = self.sut.request("POST", "/mock/suite", other)

        # Assert
        self.assertEqual(result, {"version": "", "tests": []})

    def test_library_displays_counts_without_exposing_test_values(self) -> None:
        # Arrange
        self._store()
        sut = self.library

        # Act
        result = sut.browse(self.location)

        # Assert
        items = cast(list[dict[str, object]], result["items"])
        self.assertEqual(items[0]["test_count"], 2)
        self.assertNotIn("Uppercase", str(result))
        self.assertNotIn("milk", str(result))

    def test_another_window_cannot_overwrite_a_newer_suite(self) -> None:
        # Arrange
        stored = self._store()
        self.suite["tests"].pop()
        sut = self._store

        # Act
        with self.assertRaises(ValueError) as error:
            sut()

        # Assert
        self.assertIn("another window", str(error.exception))
        self.assertEqual(self.sut.request("POST", "/mock/suite", self.saved),
                         {**stored, "tests": [{"name": "Uppercase", "case": self.first},
                                             {"name": "Sample", "case": self.second}]})

    def test_deleting_the_last_test_removes_only_this_skills_suite(self) -> None:
        # Arrange
        stored = self._store()
        before = self.library.file.read_bytes()

        # Act
        response = self.sut.request("POST", "/mock/store", dict(self.saved, **stored, clear=True))

        # Assert
        self.assertEqual(response, {"version": ""})
        self.assertEqual(self.library.file.read_bytes(), before)
        self.assertEqual(self.sut.request("POST", "/mock/suite", self.saved), {"version": "", "tests": []})

    def test_incompatible_tests_remain_exportable_after_new_inputs_are_added(self) -> None:
        # Arrange
        self._store()
        changed = self.library.change("save", dict(self.saved, steps=[{"script": self.script, "inputs": ["new"]}],
                                                   draft=True))

        # Act
        result = self.sut.request("POST", "/mock/suite", changed)

        # Assert
        self.assertIn("Expected mock inputs: new", str(result))
        self.assertIn("'original'", str(result))
        self.assertIn("tea", str(result))

    def test_running_a_saved_draft_does_not_require_publication(self) -> None:
        # Arrange
        before = folder_bytes(self.profile)
        data = dict(self.saved, mock=json.dumps(self.first), approved=["scripts/step-1.py"])
        sut = self._run

        # Act
        result = sut(data)

        # Assert
        self.assertEqual(result["actual"]["stdout"], "TEA")
        self.assertEqual(folder_bytes(self.profile), before)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_import_cannot_approve_its_own_real_code(self) -> None:
        # Arrange
        data = dict(self.saved, mock=json.dumps(self.first))

        # Act
        with self.assertRaises(ValueError) as error:
            self.sut.request("POST", "/mock/run", data)

        # Assert
        self.assertIn("confirm", str(error.exception))

    def test_approved_request_cannot_replace_the_saved_script(self) -> None:
        # Arrange
        steps = [{"script": "print('changed')", "inputs": ["value"]}]
        data = dict(self.saved, steps=steps, mock=json.dumps(self.first), approved=["scripts/step-1.py"])

        # Act
        with self.assertRaises(ValueError) as error:
            self.sut.request("POST", "/mock/run", data)

        # Assert
        self.assertIn("Save the current draft", str(error.exception))

    def test_new_revision_requires_fresh_review(self) -> None:
        # Arrange
        data = dict(self.saved, mock=json.dumps(self.first), approved=["scripts/step-1.py"])
        self.library.change("save", dict(self.saved, description="Changed", draft=True))

        # Act
        with self.assertRaises(ValueError) as error:
            self.sut.request("POST", "/mock/run", data)

        # Assert
        self.assertIn("board changed", str(error.exception))

    def test_stop_terminates_an_active_script_and_releases_its_workspace(self) -> None:
        # Arrange
        marker = self.base / "started"
        script = f"import time\nfrom pathlib import Path\nPath({str(marker)!r}).touch()\ntime.sleep(60)"
        board = self.library.change("save", dict(self.saved, steps=[{"script": script, "inputs": ["value"]}], draft=True))
        data = dict(board, mock=json.dumps(self.first), approved=["scripts/step-1.py"])
        current = self.sut.request("POST", "/mock/run", data)
        assert isinstance(current, dict)
        job = {"job": current["job"]}
        self._wait_for_marker()
        sut = self._stop

        # Act
        with self.assertRaises(ValueError) as error:
            sut(job)

        # Assert
        self.assertIn("cancelled", str(error.exception))
        self.assertEqual(list(self.folder.iterdir()), [])

    def _stop(self, job: dict[str, object]) -> None:
        self.sut.request("POST", "/mock/stop", job)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            time.sleep(0.02)
            self.sut.request("POST", "/mock/status", job)

    def _wait_for_marker(self) -> None:
        marker = self.base / "started"
        deadline = time.monotonic() + 5
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(marker.exists())
