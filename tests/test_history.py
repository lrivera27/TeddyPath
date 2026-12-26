"""History and appearance behavior through the local editor boundary."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from teddypath.editor import Editor


class HistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.profile = Path(temp.name)
        self.folder = self.profile / "skills"
        self.folder.mkdir()
        self.editor = Editor(self.profile)
        self.editor.library.configure("folder:" + str(self.folder))
        self.first = self.editor.library.change("create", {
            "name": "Notes", "steps": ["Original"], "layout": [{"x": 44, "y": 22}], "snap": True,
        })

    def test_restore_preserves_work_and_publication_until_save(self) -> None:
        library = self.editor.library
        latest = library.change("save", dict(self.first, steps=["New"], label="Rewrite", snap=False))
        entry = self.folder / "notes" / "skill.toml"
        before = entry.read_bytes()
        working = {"name": "Notes", "steps": [{"brief": "Unfinished", "passes": 3}]}
        restored = library.change("restore", dict(latest, working=working, version=1))
        self.assertEqual(entry.read_bytes(), before)
        self.assertTrue(restored["pending"])
        self.assertTrue(restored["snap"])
        self.assertEqual(restored["steps"], ["Original"])
        self.assertEqual(restored["layout"], self.first["layout"])
        reopened = Editor(self.profile).library
        labels = [v["label"] for v in reopened.skills[0]["history"]]
        self.assertEqual(labels, ["Skill saved", "Rewrite", "Unsaved edits before restore", "Restored version 1"])
        saved = reopened.change("save", restored)
        self.assertIn(b"Original", entry.read_bytes())
        recovered = reopened.change("restore", dict(saved, version=3))
        self.assertEqual(recovered["steps"], [{"brief": "Unfinished", "passes": 3, "loop_from": 1}])
        self.assertIn(b"Original", entry.read_bytes())

    def test_invocation_setting_survives_preview_save_and_restore(self) -> None:
        library = self.editor.library
        folder = self.folder / "notes"
        policy = folder / "agents/openai.yaml"
        entry = folder / "SKILL.md"
        self.assertTrue(self.first["model_invocable"])
        with self.assertRaises(ValueError):
            library.change("save", dict(self.first, model_invocable="false"))
        draft = library.change("save", dict(self.first, model_invocable=False, preview=True))
        self.assertTrue(draft["pending"])
        self.assertFalse(policy.exists())
        files = library.change("files", draft)["contents"]
        assert isinstance(files, dict)
        self.assertEqual(files["agents/openai.yaml"], "policy:\n  allow_implicit_invocation: false\n")
        self.assertIn("\ndisable-model-invocation: true\n---", files["SKILL.md"])
        saved = library.change("save", draft)
        self.assertFalse(saved["pending"])
        self.assertEqual(policy.read_text(encoding="utf-8"), files["agents/openai.yaml"])
        self.assertEqual(entry.read_text(encoding="utf-8"), files["SKILL.md"])
        reopened = Editor(self.profile).library
        self.assertFalse(reopened.change("inspect", saved)["model_invocable"])
        self.assertEqual(reopened.browse(reopened.saved_location(), "notes")["text"], files["SKILL.md"])
        restored = reopened.change("restore", dict(saved, version=1))
        self.assertTrue(restored["model_invocable"])
        self.assertTrue(restored["pending"])
        reopened.change("save", restored)
        self.assertFalse(policy.exists())
        self.assertNotIn("disable-model-invocation", entry.read_text(encoding="utf-8"))

    def test_invalid_and_stale_requests_do_not_modify_history(self) -> None:
        library = self.editor.library
        saved = library.change("save", dict(self.first, draft=True, label="Ready"))
        before = library.file.read_bytes()
        for version in (False, 0, -1, 3, "1"):
            with self.assertRaises(ValueError):
                library.change("restore", dict(saved, version=version))
        with self.assertRaises(ValueError):
            library.change("restore", dict(self.first, version=1))
        with self.assertRaises(ValueError):
            library.change("restore", dict(saved, version=1, working={"steps": []}))
        self.assertEqual(library.file.read_bytes(), before)

    def test_preview_and_movement_do_not_flood_history(self) -> None:
        library = self.editor.library
        saved = library.change("save", dict(self.first, preview=True))
        running = library.change("start", saved)
        done = library.change("complete", running)
        edited = library.change("edit", done)
        moved = library.change("layout", dict(edited, layout=[{"x": 0, "y": 22}]))
        self.assertEqual(len(library.skills[0]["history"]), 1)
        restored = library.change("restore", dict(moved, version=1))
        self.assertEqual(library.skills[0]["history"][1]["draft"]["layout"], moved["layout"])
        self.assertEqual(restored["layout"], self.first["layout"])
        self.assertNotIn("history", restored)

    def test_theme_is_profile_specific_and_independent_of_library(self) -> None:
        before = self.editor.library.file.read_bytes()
        self.editor.request("POST", "/theme", {"theme": "dark"})
        self.assertIn(b'data-theme="dark"', Editor(self.profile).html())
        self.assertIn(b'data-theme="light"', Editor(self.profile / "other").html())
        with self.assertRaises(ValueError):
            self.editor.request("POST", "/theme", {"theme": "unknown"})
        self.editor.request("POST", "/theme", {"theme": "light"})
        self.assertIn(b'data-theme="light"', Editor(self.profile).html())
        self.assertEqual(self.editor.library.file.read_bytes(), before)
