import json
import shutil

from teddypath.library import Library

from .fixture import COUNT, SkillLibrary, folder_bytes


class SkillFolderTests(SkillLibrary):
    def test_short_instruction_lives_only_in_the_plan(self) -> None:
        # Arrange
        sut = self.library
        folder = self.folder / "trail-note"

        # Act
        sut.change("create", {"name": "Trail note", "steps": ["Summarize the walk."]})

        # Assert
        self.assertCountEqual(list(folder.iterdir()), [folder / "SKILL.md", folder / "skill.toml", folder / "scripts"])
        self.assertNotIn("Summarize the walk.", (folder / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Summarize the walk.", (folder / "skill.toml").read_text(encoding="utf-8"))

    def test_replacing_a_short_instruction_keeps_a_long_one_in_the_plan(self) -> None:
        # Arrange
        sut = self.library
        draft = sut.change("create", {"name": "Trail note", "steps": ["Summarize the walk."]})
        folder = self.folder / "trail-note"
        replacement = dict(draft, steps=["Long instruction. " * 90])

        # Act
        sut.change("save", replacement)

        # Assert
        self.assertIn("Long instruction", (folder / "skill.toml").read_text(encoding="utf-8"))
        self.assertNotIn("Long instruction", (folder / "SKILL.md").read_text(encoding="utf-8"))

    def test_browse_recognizes_a_copy_of_a_single_instruction_skill(self) -> None:
        # Arrange
        sut = self.library
        sut.change("create", {"name": "Trail note", "steps": ["Summarize the walk."]})
        shutil.copytree(self.folder / "trail-note", self.folder / "copy")

        # Act
        result = sut.browse(self.location)

        # Assert
        self.assertEqual(result["external"], ["copy"])

    def test_single_script_bundle_is_self_contained_and_documents_its_input(self) -> None:
        # Arrange
        sut = self.library
        skill = self.folder / "count-words"

        # Act
        sut.change("create", {"name": "Count words", "steps": [{"script": COUNT, "inputs": ["document"]}]})

        # Assert
        entry = (skill / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('scripts/run.py start "document=<value>"', entry)
        self.assertIn("scripts/run.py config", entry)
        self.assertIn("stdout exactly", entry)
        self.assertNotIn(str(self.base), entry)
        self.assertEqual(set(folder_bytes(skill)), {"SKILL.md", "scripts/step-1.py", "skill.toml", "scripts/run.py"})
        self.assertEqual((skill / "scripts/step-1.py").read_text(encoding="utf-8"), COUNT)


class LegacyInstallationTests(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        old = {"name": "Notes", "description": "Take notes", "steps": ["Ask for notes."]}
        self.root = self.folder / "notes"
        (self.root / "references").mkdir(parents=True)
        (self.root / "SKILL.md").write_text(
            '---\nname: "notes"\ndescription: "Take notes"\n---\n\n'
            "Read [step 1](references/step-1.md) and follow it.\n"
            "Open only the current step. Wait for required answers and resolve failures before following the next link.\n"
            "Resolve each link relative to the file containing it.\n", encoding="utf-8", newline="\n",
        )
        legacy = dict(old, installed=dict(old, slug="notes"), id="old", revision="one", index=None, project=self.location)
        self.library.file.write_text(json.dumps({"skills": [legacy]}), encoding="utf-8")
        self.sut = Library(self.profile)
        self.step = self.root / "references/step-1.md"
        self.request: dict[str, object] = {"id": "old", "revision": "one"}

    def test_upgrade_preserves_external_edits_to_legacy_references(self) -> None:
        # Arrange
        self.step.write_text("Keep", encoding="utf-8")

        # Act
        with self.assertRaisesRegex(ValueError, "external"):
            self.sut.change("save", self.request)

        # Assert
        self.assertEqual(self.step.read_text(encoding="utf-8"), "Keep")

    def test_restoring_the_original_reference_allows_an_upgrade_to_toml(self) -> None:
        # Arrange
        self.step.write_text("Keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "external"):
            self.sut.change("save", self.request)
        self.step.write_text("Ask for notes.\n\n---\n\nThis is the final step.\n", encoding="utf-8", newline="\n")

        # Act
        self.sut.change("save", self.request)

        # Assert
        self.assertFalse(self.step.exists())
        self.assertIn("Ask for notes.", (self.root / "skill.toml").read_text(encoding="utf-8"))
