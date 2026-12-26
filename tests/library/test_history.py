"""Library history and invocation behavior."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from teddypath.editor import Editor


class SavedBoard(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name)
        self.folder = self.profile / "skills"
        self.folder.mkdir()
        self.sut = Editor(self.profile).library
        self.sut.configure("folder:" + str(self.folder))
        self.first = self.sut.change("create", {
            "name": "Notes", "steps": ["Original"], "layout": [{"x": 44, "y": 22}], "snap": True,
        })


class HistoryTests(SavedBoard):
    def _revise(self) -> dict[str, object]:
        return self.sut.change("save", dict(self.first, steps=["New"], label="Rewrite", snap=False))

    def _restore(self, latest: dict[str, object]) -> dict[str, object]:
        working = {"name": "Notes", "steps": [{"brief": "Unfinished", "passes": 3}]}
        return self.sut.change("restore", dict(latest, working=working, version=1))

    def test_restore_preserves_work_and_publication_until_save(self) -> None:
        # Arrange
        latest = self._revise()
        entry = self.folder / "notes/skill.toml"
        before = entry.read_bytes()

        # Act
        restored = self._restore(latest)

        # Assert
        self.assertEqual(entry.read_bytes(), before)
        self.assertTrue(restored["pending"])
        self.assertTrue(restored["snap"])
        self.assertEqual(restored["steps"], ["Original"])
        self.assertEqual(restored["layout"], self.first["layout"])
        reopened = Editor(self.profile).library
        labels = [v["label"] for v in reopened.skills[0]["history"]]
        self.assertEqual(labels, ["Skill saved", "Rewrite", "Unsaved edits before restore", "Restored version 1"])

    def test_unsaved_edits_can_be_recovered_after_republishing(self) -> None:
        # Arrange
        restored = self._restore(self._revise())
        sut = Editor(self.profile).library
        saved = sut.change("save", restored)
        entry = self.folder / "notes/skill.toml"
        self.assertIn(b"Original", entry.read_bytes())

        # Act
        recovered = sut.change("restore", dict(saved, version=3))

        # Assert
        self.assertEqual(recovered["steps"], [{"brief": "Unfinished", "passes": 3, "loop_from": 1}])
        self.assertIn(b"Original", entry.read_bytes())

    def test_invalid_and_stale_requests_do_not_modify_history(self) -> None:
        # Arrange
        saved = self.sut.change("save", dict(self.first, draft=True, label="Ready"))
        before = self.sut.file.read_bytes()
        invalid = [dict(saved, version=version) for version in (False, 0, -1, 3, "1")]
        invalid.append(dict(self.first, version=1))
        invalid.append(dict(saved, version=1, working={"steps": []}))

        # Act
        self._reject(invalid)

        # Assert
        self.assertEqual(self.sut.file.read_bytes(), before)

    def _reject(self, requests: list[dict[str, object]]) -> None:
        for request in requests:
            with self.subTest(request=request), self.assertRaises(ValueError):
                self.sut.change("restore", request)

    def test_preview_and_movement_do_not_flood_history(self) -> None:
        # Arrange
        saved = self.sut.change("save", dict(self.first, preview=True))
        running = self.sut.change("start", saved)
        done = self.sut.change("complete", running)
        edited = self.sut.change("edit", done)
        moved = self.sut.change("layout", dict(edited, layout=[{"x": 0, "y": 22}]))
        self.assertEqual(len(self.sut.skills[0]["history"]), 1)

        # Act
        restored = self.sut.change("restore", dict(moved, version=1))

        # Assert
        self.assertEqual(self.sut.skills[0]["history"][1]["draft"]["layout"], moved["layout"])
        self.assertEqual(restored["layout"], self.first["layout"])
        self.assertNotIn("history", restored)


class InvocationTests(SavedBoard):
    def setUp(self) -> None:
        super().setUp()
        self.policy = self.folder / "notes/agents/openai.yaml"
        self.entry = self.folder / "notes/SKILL.md"

    def test_invocation_requires_a_boolean(self) -> None:
        # Arrange
        invalid = dict(self.first, model_invocable="false")

        # Act
        with self.assertRaises(ValueError):
            self.sut.change("save", invalid)

        # Assert
        self.assertTrue(self.first["model_invocable"])
        self.assertFalse(self.policy.exists())

    def test_preview_shows_manual_policy_without_installing_it(self) -> None:
        # Arrange
        draft = self.sut.change("save", dict(self.first, model_invocable=False, preview=True))

        # Act
        files = self.sut.change("files", draft)["contents"]

        # Assert
        self.assertTrue(draft["pending"])
        self.assertFalse(self.policy.exists())
        assert isinstance(files, dict)
        self.assertEqual(files["agents/openai.yaml"], "policy:\n  allow_implicit_invocation: false\n")
        self.assertIn("\ndisable-model-invocation: true\n---", files["SKILL.md"])

    def test_save_matches_preview_and_reopens_as_manual(self) -> None:
        # Arrange
        draft = self.sut.change("save", dict(self.first, model_invocable=False, preview=True))
        files = self.sut.change("files", draft)["contents"]
        assert isinstance(files, dict)

        # Act
        saved = self.sut.change("save", draft)

        # Assert
        self.assertFalse(saved["pending"])
        self.assertEqual(self.policy.read_text(encoding="utf-8"), files["agents/openai.yaml"])
        self.assertEqual(self.entry.read_text(encoding="utf-8"), files["SKILL.md"])
        reopened = Editor(self.profile).library
        self.assertFalse(reopened.change("inspect", saved)["model_invocable"])
        self.assertEqual(reopened.browse(reopened.saved_location(), "notes")["text"], files["SKILL.md"])

    def test_saving_restored_invocation_policy_removes_both_restrictions(self) -> None:
        # Arrange
        saved = self.sut.change("save", dict(self.first, model_invocable=False))
        sut = Editor(self.profile).library
        restored = sut.change("restore", dict(saved, version=1))

        # Act
        sut.change("save", restored)

        # Assert
        self.assertTrue(restored["model_invocable"])
        self.assertTrue(restored["pending"])
        self.assertFalse(self.policy.exists())
        self.assertNotIn("disable-model-invocation", self.entry.read_text(encoding="utf-8"))
