import ast
import http.client
import json
from pathlib import Path
import shutil
import subprocess
import os
from urllib.parse import urlsplit
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from examples.demo.demo import Demo
from teddypath.editor import Editor
from teddypath.library import Library
from teddypath.window import Window


class LibraryTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "Team skills"
        self.root.mkdir()
        self.location = "folder:" + str(self.root)
        self.profile = self.base / "profile"
        self.library = Library(self.profile)
        self.data: dict[str, object] = {
            "name": "Review", "description": "Test: café",
            "steps": ["Read", {"python": "Count rows"}, "Report"]
        }

    def test_setup_and_profiles(self) -> None:
        self.assertIsNone(self.library.saved_location())
        with self.assertRaises(ValueError):
            self.library.change("create", self.data)
        self.library.configure(self.location)
        self.assertEqual(Library(self.profile).saved_location(), self.location)
        self.assertIsNone(Library(self.base / "other").saved_location())
        with self.assertRaises(ValueError):
            self.library.configure(self.location + "-missing")
        self.assertEqual(self.library.saved_location(), self.location)

    def test_preview_and_retry(self) -> None:
        self.library.configure(self.location)
        draft = self.library.change("create", dict(self.data, preview=True))
        self.assertEqual(list(self.root.iterdir()), [])
        first = self.library.change("start", draft)
        self.assertEqual(first["instruction"], "Read")
        self.assertNotIn("steps", first)
        second = self.library.change("complete", first)
        with self.assertRaises(ValueError):
            self.library.change("complete", first)
        self.assertIn("Count rows", str(second["instruction"]))
        self.assertEqual(Library(self.profile).change("inspect", draft), second)
        third = self.library.change("complete", second)
        done = self.library.change("complete", third)
        self.assertEqual(done["mode"], "done")
        self.assertEqual(self.library.change("edit", done)["steps"], self.data["steps"])

    def test_save_discover_and_protect(self) -> None:
        self.library.configure(self.location)
        draft = self.library.change("create", self.data)
        path = self.root / "review"
        entry = (path / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("café", entry)
        self.assertNotIn("Count rows", entry)
        shutil.copytree(path, self.root / "copy")
        foreign = self.root / "foreign"
        foreign.mkdir()
        (foreign / "SKILL.md").write_text("Keep", encoding="utf-8")
        self.assertEqual(self.library.browse(self.location)["external"], ["copy"])
        with self.assertRaises(ValueError):
            self.library.browse(self.location, "foreign")
        with self.assertRaises(ValueError):
            self.library.change("create", dict(self.data, name="Foreign"))
        saved = self.library.change("save", dict(draft, steps=["Replacement"]))
        self.assertFalse((path / "references/step-2.md").exists())
        (path / "SKILL.md").write_text("External", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.library.change("save", saved)
        self.assertEqual((path / "SKILL.md").read_text(encoding="utf-8"), "External")

    def test_stale_session_rolls_back(self) -> None:
        self.library.configure(self.location)
        stale = Library(self.profile)
        self.library.change("create", self.data)
        with self.assertRaises(ValueError):
            stale.change("create", dict(self.data, name="Other"))
        self.assertFalse((self.root / "other").exists())

    def test_invalid_steps(self) -> None:
        self.library.configure(self.location)
        for value in ([], [""], [{"python": " "}], [1], ["x"] * 51):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.library.change("create", dict(self.data, steps=value))
        self.assertEqual(list(self.root.iterdir()), [])

    def test_http_session(self) -> None:
        with Window(Editor(self.profile)) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                client = http.client.HTTPConnection(server.host, timeout=5)
                client.request("GET", "/location")
                self.assertEqual(client.getresponse().status, 401)
                auth = {"Authorization": "Bearer " + server.token}
                client.request("GET", "/location", headers=dict(auth, Origin="https://example.org"))
                self.assertEqual(client.getresponse().status, 403)
                client.request("POST", "/location", json.dumps({"project": self.location}), auth)
                self.assertEqual(client.getresponse().status, 200)
                client.request("POST", "/skill/create", json.dumps(self.data), auth)
                self.assertEqual(client.getresponse().status, 200)
                client.close()
            finally:
                server.shutdown()
                thread.join()


class OfflineTests(unittest.TestCase):
    def test_annotations_and_imports(self) -> None:
        scripts = [ROOT / "TeddyPath.pyw", ROOT / "build.py"]
        for directory in ("examples", "teddypath", "tests"):
            scripts.extend((ROOT / directory).rglob("*.py"))
        local = {"examples", "teddypath", "tests"}
        for path in scripts:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertIn(alias.name.split(".")[0], sys.stdlib_module_names | local)
                if isinstance(node, ast.ImportFrom) and not node.level:
                    self.assertIn((node.module or "").split(".")[0], sys.stdlib_module_names | local)
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                self.assertIsNotNone(node.returns, (path, node.name))
                args = node.args
                for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
                    if arg and arg.arg not in ("self", "cls"):
                        self.assertIsNotNone(arg.annotation, (path, node.name, arg.arg))

    def test_portable_app(self) -> None:
        with TemporaryDirectory(prefix="Offline copy ") as temp:
            root = Path(temp)
            package = root / "TeddyPath.pyzw"
            subprocess.run([sys.executable, "-I", "-S", "-B", str(ROOT / "build.py"), str(package)],
                           check=True, cwd=root, stdout=subprocess.DEVNULL)
            with ZipFile(package) as archive:
                for name in archive.namelist():
                    self.assertTrue(name == "__main__.py" or name.startswith("teddypath/"))
                    if name != "teddypath/icon.png":
                        self.assertIn(Path(name).suffix, (".py", ".js", ".css", ".html"))
            env = dict(os.environ, LOCALAPPDATA=temp, PATH="")
            with subprocess.Popen([sys.executable, "-I", "-S", "-B", str(package), "--no-browser"],
                                  cwd=root, env=env, stdout=subprocess.PIPE, text=True) as process:
                try:
                    assert process.stdout is not None
                    url = urlsplit(process.stdout.readline().strip())
                    headers = {"Authorization": "Bearer " + url.fragment}
                    client = http.client.HTTPConnection(url.netloc, timeout=5)
                    client.request("GET", "/")
                    page = client.getresponse().read()
                    self.assertIn(b"Choose folder", page)
                    self.assertIn(b"class Board", page)
                    self.assertEqual(page.count(b"data:image/png;base64,iVBOR"), 2)
                    self.assertIn(b"function openSkill", page)
                    self.assertNotIn(b"/* app.css */", page)
                    client.request("GET", "/location", headers=headers)
                    self.assertEqual(json.loads(client.getresponse().read()), {"saved": None})
                    destination = root / "Skills"
                    destination.mkdir()
                    client.request("POST", "/location", json.dumps({"project": f"folder:{destination}"}), headers)
                    self.assertEqual(client.getresponse().status, 200)
                    data: dict[str, object] = {"name": "Hello", "steps": [{
                        "script": "print('hello')",
                        "verify": "import sys\nif sys.stdin.read() != 'hello': sys.exit('Wrong output')",
                    }]}
                    client.request("POST", "/skill/create", json.dumps(data), headers)
                    self.assertEqual(client.getresponse().status, 200)
                    client.request("POST", "/close", headers=headers)
                    self.assertEqual(client.getresponse().status, 200)
                    client.close()
                    self.assertEqual(process.wait(timeout=8), 0)
                    script = destination / "hello" / "scripts" / "run.py"
                    result = subprocess.check_output(
                        [sys.executable, "-I", "-S", "-B", str(script), "start", "--directory", str(root)],
                        cwd=root, env=env, encoding="utf-8", timeout=10,
                    )
                    self.assertTrue(result.endswith("hello\nDONE\n"))
                finally:
                    if process.poll() is None:
                        process.terminate()

    def test_demo(self) -> None:
        demo = Demo()
        self.addCleanup(demo.close)
        demo.request("POST", "/start", {})
        self.assertIn("BLOCKED", str(demo.request("POST", "/missing", {})))
        report = demo.request("POST", "/sample", {})
        self.assertIn("A102", str(report))
        self.assertIn("DONE", str(demo.request("POST", "/finish", {})))


if __name__ == "__main__":
    unittest.main()
