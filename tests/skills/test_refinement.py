import tomllib

from teddypath.library import Library

from .fixture import COUNT, POSITIVE, SkillRun, StandaloneSkill


class RefinementTests(StandaloneSkill):
    def setUp(self) -> None:
        super().setUp()
        self.brief_data: dict[str, object] = {"name": "Count", "steps": [
            {"brief": "Count words", "inputs": ["document"], "output": "count", "verify": POSITIVE},
        ]}
        self.root = self.folder / "count"
        self.script = self.root / "scripts/step-1.py"
        self.brief = self.root / "REFINE.md"

    def test_brief_identifies_the_missing_script_bindings_and_check(self) -> None:
        # Arrange
        sut = self.library

        # Act
        sut.change("create", self.brief_data)

        # Assert
        brief = self.brief.read_text(encoding="utf-8")
        self.assertIn("Count words", brief)
        self.assertIn("scripts/step-1.py", brief)
        self.assertIn("document", brief)
        self.assertIn("count", brief)
        self.assertIn("check-1.py", brief)

    def test_runner_keeps_the_missing_implementation_pending(self) -> None:
        # Arrange
        self.library.change("create", self.brief_data)
        sut = SkillRun(self.base, self.root, self.run_dir)

        # Act
        result = sut.start(f"document={self.document}")

        # Assert
        self.assertIn("step-1.py", self._blocked(result))
        self._progress(0)

    def test_section_briefs_link_only_their_own_scripts_and_import_them_from_the_same_folder(self) -> None:
        # Arrange
        steps = [
            {"section": {"name": "Read", "count": 1}, "brief": "Count words",
             "inputs": ["document"], "output": "count", "verify": POSITIVE},
            {"section": {"name": "Print", "count": 1}, "brief": "Print the count", "inputs": ["count"]},
        ]
        saved = self.library.change("create", dict(self.brief_data, steps=steps))
        read = self.root / "scripts/01-read"
        report = self.root / "scripts/02-print"
        entry = self.brief.read_text(encoding="utf-8")
        detail = (read / "REFINE.md").read_text(encoding="utf-8")
        (read / "step-1.py").write_text(COUNT, encoding="utf-8")
        expected_source = (read / "step-1.py").read_bytes()
        (report / "step-2.py").write_text("import sys\nprint(sys.argv[1])", encoding="utf-8")
        sut = self.library

        # Act
        sut.change("sync", saved)

        # Assert
        steps_after: list[dict[str, str]] = tomllib.loads((self.root / "skill.toml").read_text(encoding="utf-8"))["steps"]
        self.assertEqual(steps_after[0]["source"].encode("utf-8"), expected_source)
        self.assertEqual(steps_after[0]["verify"], "scripts/01-read/check-1.py")
        self.assertEqual(steps_after[1]["execute"], "scripts/02-print/step-2.py")
        self.assertNotIn("brief", steps_after[1])
        self.assertIn("[Read](scripts/01-read/REFINE.md)", entry)
        self.assertIn("[Print](scripts/02-print/REFINE.md)", entry)
        self.assertNotIn("step-1.py", entry)
        self.assertIn("scripts/01-read/step-1.py", detail)
        self.assertIn("scripts/01-read/check-1.py", detail)
        self.assertIn("Count words", detail)
        self.assertNotIn("Print the count", detail)
        self.assertFalse(self.script.exists())
        self.assertEqual((read / "step-1.py").read_text(encoding="utf-8"), COUNT)
        self.assertEqual(list(self.root.rglob("REFINE.md")), [])

    def test_new_implementation_can_resume_the_pending_run(self) -> None:
        # Arrange
        self.library.change("create", self.brief_data)
        sut = SkillRun(self.base, self.root, self.run_dir)
        self._blocked(sut.start(f"document={self.document}"))
        self.script.write_bytes(COUNT.encode("utf-8"))

        # Act
        result = sut.next()

        # Assert
        self.assertEqual(self._stdout(result), "4\n")

    def test_import_rejects_a_missing_implementation(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.brief_data)
        before = sut.file.read_bytes()

        # Act
        with self.assertRaises(ValueError):
            sut.change("sync", saved)

        # Assert
        self.assertEqual(sut.file.read_bytes(), before)

    def test_import_rejects_unrelated_files_without_changing_the_draft(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.brief_data)
        before = sut.file.read_bytes()
        self.script.write_bytes(COUNT.encode("utf-8"))
        (self.root / "other.txt").touch()

        # Act
        with self.assertRaises(ValueError):
            sut.change("sync", saved)

        # Assert
        self.assertEqual(sut.file.read_bytes(), before)

    def test_import_after_removing_unrelated_files_matches_the_installed_skill(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.brief_data)
        self.script.write_bytes(COUNT.encode("utf-8"))
        extra = self.root / "other.txt"
        extra.touch()
        with self.assertRaises(ValueError):
            sut.change("sync", saved)
        extra.unlink()

        # Act
        imported = sut.change("sync", saved)

        # Assert
        self.assertFalse(imported["pending"])
        reopened = Library(self.profile).change("inspect", imported)
        planned = sut.change("files", reopened)
        self.assertEqual(planned["contents"], {
            file.relative_to(self.root).as_posix(): file.read_bytes().decode("utf-8")
            for file in self.root.rglob("*") if file.is_file()
        })

    def test_resaving_preserves_the_imported_source_and_retires_the_brief(self) -> None:
        # Arrange
        sut = self.library
        saved = sut.change("create", self.brief_data)
        self.script.write_bytes(COUNT.encode("utf-8"))
        imported = sut.change("sync", saved)

        # Act
        sut.change("save", imported)

        # Assert
        self.assertEqual(self.script.read_text(encoding="utf-8"), COUNT)
        self.assertFalse(self.brief.exists())
