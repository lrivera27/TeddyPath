import ast
from contextlib import contextmanager
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final, Iterator
import unittest
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT: Final = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from examples.demo.demo import Demo


def _sources() -> list[Path]:
    scripts = [ROOT / "TeddyPath.pyw", ROOT / "build.py"]
    if (ROOT / "lint.py").is_file():
        scripts.append(ROOT / "lint.py")
    for directory in ("examples", "teddypath", "tests", "lint_rules"):
        scripts.extend((ROOT / directory).rglob("*.py"))

    return scripts


def _problems(paths: list[Path]) -> list[str]:
    local = {"examples", "teddypath", "tests", "lint", "lint_rules"}
    allowed = sys.stdlib_module_names | local
    problems: list[str] = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 11))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                problems.extend(alias.name for alias in node.names if alias.name.partition(".")[0] not in allowed)
            if isinstance(node, ast.ImportFrom) and not node.level and (node.module or "").partition(".")[0] not in allowed:
                problems.append(f"{path}:{node.lineno} dependency {node.module}")
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.returns is None:
                problems.append(f"{path}:{node.lineno} return type for {node.name}")

            args = node.args
            for arg in [*args.posonlyargs, *args.args, *args.kwonlyargs, args.vararg, args.kwarg]:
                if arg and arg.arg not in ("self", "cls") and arg.annotation is None:
                    problems.append(f"{path}:{node.lineno} parameter {arg.arg}")

    return problems


@dataclass(frozen=True, slots=True)
class LocalEditor:
    client: http.client.HTTPConnection
    headers: dict[str, str]


class OfflineTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Offline copy ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.package = self.root / "TeddyPath.pyzw"
        self.env = dict(os.environ, LOCALAPPDATA=temp.name, PATH="", TEMP=temp.name, TMP=temp.name)

    def test_annotations_and_imports(self) -> None:
        # Arrange
        paths = _sources()

        # Act
        problems = _problems(paths)

        # Assert
        self.assertEqual(problems, [])

    def test_archive_contains_only_application_modules_and_assets(self) -> None:
        # Arrange
        allowed = {".py", ".js", ".css", ".html"}

        # Act
        self._build()

        # Assert
        with ZipFile(self.package) as archive:
            names = set(archive.namelist())
        self.assertIn("__main__.py", names)
        self.assertIn("teddypath/icon.png", names)
        self.assertIn("teddypath/editor/session.py", names)
        self.assertTrue(all(name.startswith("teddypath/") for name in names - {"__main__.py"}))
        self.assertEqual({Path(name).suffix for name in names - {"teddypath/icon.png"}}, allowed)

    def test_build_reports_a_unicode_destination_when_redirected(self) -> None:
        # Arrange
        output = self.root / "雪 🐻" / "TeddyPath.pyzw"
        command = [sys.executable, "-S", "-B", str(ROOT / "build.py"), str(output)]
        env = dict(self.env, PYTHONIOENCODING="ascii")

        # Act
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, timeout=20)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8").strip(), str(output))
        self.assertTrue(output.is_file())

    def test_redirected_help_works_in_a_unicode_folder(self) -> None:
        # Arrange
        self.package = self.root / "雪 🐻" / "テスト.pyzw"
        self._build()
        command = [sys.executable, "-S", "-B", str(self.package), "--help"]
        env = dict(self.env, PYTHONIOENCODING="ascii")

        # Act
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, timeout=15)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("テスト.pyzw", result.stdout.decode("utf-8"))
        self.assertIn(b"skills --help", result.stdout)

    def test_portable_app(self) -> None:
        # Arrange
        self._build()
        destination = self.root / "Skills"
        destination.mkdir()
        data: dict[str, object] = {"name": "Hello", "steps": [{
            "script": "print('hello')",
            "verify": "import sys\nif sys.stdin.read() != 'hello': sys.exit('Wrong output')",
        }]}

        # Act
        with self._portable_editor() as editor:
            client = editor.client
            headers = editor.headers
            page = self._request(client, "GET", "/")
            location = self._request(client, "GET", "/location", headers)
            self._request(client, "POST", "/location", headers, {"project": f"folder:{destination}"})
            self._request(client, "POST", "/skill/create", headers, data)

        # Assert
        self.assertIn(b"Choose folder", page)
        self.assertIn(b"class Board", page)
        self.assertEqual(page.count(b"data:image/png;base64,iVBOR"), 2)
        self.assertIn(b"function openSkill", page)
        self.assertNotIn(b"/* app.css */", page)
        self.assertNotIn(b"/* files.js */", page)
        self.assertEqual(json.loads(location), {"saved": None})
        script = destination / "hello" / "scripts" / "run.py"
        self.package.unlink()
        result = subprocess.check_output(
            [sys.executable, "-I", "-S", "-B", str(script), "start", "--directory", str(self.root)],
            cwd=self.root, env=self.env, encoding="utf-8", timeout=10,
        )
        self.assertEqual(result, "hello\n")

    def test_demo(self) -> None:
        # Arrange
        demo = Demo()
        self.addCleanup(demo.close)
        demo.request("POST", "/start", {})
        missing = demo.request("POST", "/missing", {})
        report = demo.request("POST", "/sample", {})

        # Act
        done = demo.request("POST", "/finish", {})

        # Assert
        self.assertIn("BLOCKED", str(missing))
        self.assertIn("A102", str(report))
        self.assertIn("DONE", str(done))

    def _build(self) -> None:
        subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(ROOT / "build.py"), str(self.package)],
            check=True, cwd=self.root, stdout=subprocess.DEVNULL, env=self.env, timeout=20,
        )

    @contextmanager
    def _portable_editor(self) -> Iterator[LocalEditor]:
        command = [sys.executable, "-I", "-S", "-B", str(self.package), "--no-browser"]
        with subprocess.Popen(command, cwd=self.root, env=self.env, stdout=subprocess.PIPE, encoding="utf-8") as process:
            try:
                assert process.stdout is not None
                url = urlsplit(process.stdout.readline().strip())
                headers = {"Authorization": "Bearer " + url.fragment}
                client = http.client.HTTPConnection(url.netloc, timeout=5)
                self.addCleanup(client.close)
                yield LocalEditor(client, headers)
                self._request(client, "POST", "/close", headers)
                self.assertEqual(process.wait(timeout=8), 0)
            finally:
                if process.poll() is None:
                    process.terminate()

    def _request(
        self,
        client: http.client.HTTPConnection,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        data: dict[str, object] | None = None,
    ) -> bytes:
        body = json.dumps(data) if data is not None else None
        client.request(method, path, body, headers or {})
        response = client.getresponse()
        payload = response.read()
        self.assertEqual(response.status, 200, payload)
        return payload


if __name__ == "__main__":
    unittest.main()
