import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from typing import Final
import unittest

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from teddypath.library import Library


class AuthorTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.folder = self.base / "My skills"
        self.folder.mkdir()
        self.profile = self.base / "TeddyPath"
        self.entry = ["-m", "teddypath"]

    def _run(self, *args: str, fails: bool = False) -> dict[str, object]:
        result = subprocess.run(
            [sys.executable, "-S", "-B", *self.entry, *args], cwd=ROOT,
            env=dict(os.environ, LOCALAPPDATA=str(self.base)), capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, int(fails), result.stderr)
        payload: dict[str, object] = json.loads(result.stderr if fails else result.stdout)
        return payload

    def test_create_append_and_retry(self) -> None:
        self.assertIn("configure", str(self._run("list", fails=True)))
        self._run("configure", str(self.folder))
        created = self._run("create", "Read notes", "--description", "Review notes", "--step", "Read café")
        target = self.folder / "read-notes" / "skill.toml"
        original = target.read_bytes()
        library = Library(self.profile)
        library.change("layout", {**created, "layout": [{"x": 25, "y": 50, "outgoing": "top"}]})
        before = library.file.read_bytes()
        for command, name, step in (("create", "READ NOTES", "Duplicate"), ("append", "Missing", "Oops"),
                                    ("append", "Read notes", " ")):
            self.assertIn("error", self._run(command, name, "--step", step, fails=True))
        self.assertEqual(target.read_bytes(), original)
        self.assertEqual(library.file.read_bytes(), before)

        self._run("configure", str(self.folder / ".." / self.folder.name))
        saved = self._run("append", "read notes", "--step", "Summarize", "--step", "Report")
        self.assertEqual(saved["id"], created["id"])
        self.assertEqual(saved["count"], 3)
        plan = tomllib.loads(target.read_text(encoding="utf-8"))
        self.assertEqual([step["instruction"] for step in plan["steps"]], ["Read café", "Summarize", "Report"])
        skill = Library(self.profile).skills[0]
        self.assertEqual(skill["description"], "Review notes")
        self.assertEqual(skill["layout"][0]["outgoing"], "top")
        self.assertEqual(len(skill["history"]), 2)
        self.assertIn("Read notes", str(self._run("list")))

    def test_portable_draft_and_structured_append(self) -> None:
        app = self.base / "TeddyPath.pyzw"
        subprocess.run([sys.executable, "-I", "-S", "-B", str(ROOT / "build.py"), str(app)],
                       check=True, stdout=subprocess.DEVNULL)
        self.entry = ["-I", str(app), "skills"]
        self._run("configure", str(self.folder))
        self._run("create", "Review", "--step", "Read", "--draft")
        self.assertEqual(list(self.folder.iterdir()), [])
        path = self.base / "steps.json"
        path.write_text("[]", encoding="utf-8")
        self.assertIn("error", self._run("append", "Review", "--steps-file", str(path), fails=True))
        source = "print('done')"
        path.write_text(json.dumps([{"script": source, "title": "Finish"}]), encoding="utf-8")
        self._run("append", "Review", "--steps-file", str(path))
        script = self.folder / "review" / "scripts" / "step-2.py"
        self.assertEqual(script.read_text(encoding="utf-8"), source)
        script.write_text("# external edit", encoding="utf-8")
        self.assertIn("error", self._run("append", "Review", "--step", "Again", fails=True))
        self.assertEqual(script.read_text(encoding="utf-8"), "# external edit")
        self.assertEqual(len(Library(self.profile).skills[0]["steps"]), 2)
