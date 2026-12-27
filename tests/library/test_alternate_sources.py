from teddypath.library import Library

from .fixture import LocalLibrary


class AlternateSourceTests(LocalLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.library.configure(self.location)
        self.code = "# In progress \u2603\nprint(\n"
        self.brief = "Print a receipt."
        self.data = {"name": "Receipt", "steps": [{"brief": self.brief}],
                     "alternates": [{"script": self.code}]}

    def test_reopening_a_brief_recovers_the_unfinished_python(self) -> None:
        # Arrange
        saved = self.library.change("create", dict(self.data, draft=True))
        sut = Library(self.profile)

        # Act
        opened = sut.change("inspect", saved)

        # Assert
        self.assertEqual(opened["steps"], [{"brief": self.brief}])
        self.assertEqual(opened["alternates"], [{"script": self.code}])
        self.assertEqual(list(self.root.iterdir()), [])

    def test_preview_shows_only_the_selected_source_and_retains_the_other(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", dict(self.data, preview=True))

        # Act
        preview = sut.change("start", saved)

        # Assert
        self.assertEqual(preview["brief"], self.brief)
        self.assertNotIn("alternates", preview)
        self.assertIsNone(preview["script"])
        self.assertEqual(sut.change("edit", preview)["alternates"], self.data["alternates"])

    def test_inactive_code_cannot_reach_the_published_handoff(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.data)

        # Act
        files = sut.change("files", saved)

        # Assert
        self.assertNotIn("In progress", str(files))
        self.assertFalse((self.root / "receipt/scripts/step-1.py").exists())
        self.assertNotIn("alternates", sut.skills[0]["installed"])
        self.assertEqual(saved["alternates"], self.data["alternates"])

    def test_inactive_brief_stays_local_when_publishing_code(self) -> None:
        # Arrange
        sut = self.library
        data = dict(self.data, steps=[{"script": "print(42)"}], alternates=[{"brief": self.brief}])

        # Act
        saved = sut.change("create", data)

        # Assert
        self.assertEqual(saved["alternates"], [{"brief": self.brief}])
        self.assertNotIn(self.brief, str(sut.change("files", saved)))
        self.assertFalse((self.root / "receipt/REFINE.md").exists())

    def test_editing_only_the_alternate_creates_a_restorable_checkpoint(self) -> None:
        # Arrange
        saved = self.library.change("create", self.data)
        changed = self.library.change("save", dict(saved, alternates=[{"script": "print(1)"}], draft=True))
        sut = Library(self.profile)

        # Act
        restored = sut.change("restore", dict(changed, version=1))

        # Assert
        self.assertFalse(changed["pending"])
        self.assertEqual(restored["alternates"], self.data["alternates"])
        self.assertEqual(sut.skills[0]["history"][1]["draft"]["alternates"], [{"script": "print(1)"}])

    def test_restoring_an_older_board_clears_newer_alternates(self) -> None:
        # Arrange
        sut = self.library
        first = sut.change("create", dict(self.data, alternates=[]))
        changed = sut.change("save", dict(first, alternates=self.data["alternates"], draft=True))

        # Act
        restored = sut.change("restore", dict(changed, version=1, working=dict(self.data, alternates=[{"script": "x"}])))

        # Assert
        self.assertNotIn("alternates", restored)
        self.assertEqual(sut.skills[0]["history"][-2]["draft"]["alternates"], [{"script": "x"}])

    def test_import_keeps_the_brief_and_the_previous_python_is_recoverable(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.data)
        script = self.root / "receipt/scripts/step-1.py"
        script.write_text("print(42)", encoding="utf-8")

        # Act
        imported = sut.change("sync", saved)

        # Assert
        self.assertEqual(imported["steps"], [{"script": "print(42)"}])
        self.assertEqual(imported["alternates"], [{"brief": self.brief}])
        self.assertEqual(sut.change("restore", dict(imported, version=1))["alternates"], self.data["alternates"])
        self.assertEqual(script.read_text(encoding="utf-8"), "print(42)")

    def test_reordered_steps_recover_their_own_alternates_after_restart(self) -> None:
        # Arrange
        code = {"script": self.code}
        brief = {"brief": self.brief}
        script = {"script": "print(42)"}
        note = {"brief": "A different task."}
        saved = self.library.change("create", dict(self.data, steps=[brief, script], alternates=[code, note]))
        sut = self.library

        # Act
        sut.change("save", dict(saved, steps=[script, brief], alternates=[note, code], draft=True))

        # Assert
        opened = Library(self.profile).change("inspect", saved)
        self.assertEqual(opened["steps"], [script, brief])
        self.assertEqual(opened["alternates"], [note, code])

    def test_clearing_hidden_code_removes_it_from_the_current_board_only(self) -> None:
        # Arrange
        saved = self.library.change("create", self.data)
        sut = self.library

        # Act
        cleared = sut.change("save", dict(saved, alternates=[{}], draft=True))

        # Assert
        self.assertNotIn("alternates", cleared)
        self.assertEqual(sut.skills[0]["history"][0]["draft"]["alternates"], self.data["alternates"])

    def test_invalid_alternates_leave_the_last_draft_and_installation_intact(self) -> None:
        # Arrange
        saved = self.library.change("create", self.data)
        before = self.library.file.read_bytes()
        plan = self.root / "receipt/skill.toml"
        original = plan.read_bytes()

        # Act
        self._reject_alternates(saved)

        # Assert
        self.assertEqual(self.library.file.read_bytes(), before)
        self.assertEqual(plan.read_bytes(), original)

    def _reject_alternates(self, saved: dict[str, object]) -> None:
        invalid: list[object] = [
            None, {}, [False], [{}, {}], [{"unknown": "x"}], [{"script": 3}],
            [{"brief": "Duplicate active source"}], [{"script": "🍐" * 16_385}], [{"text": "a" * 4001}],
        ]
        for index, value in enumerate(invalid):
            with self.subTest(case=index), self.assertRaises(ValueError):
                self.library.change("save", dict(saved, alternates=value))
