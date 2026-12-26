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
