from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final
import unittest

from teddypath.library import Library
from teddypath.runner import State, TestSuite
from teddypath.skills.definition import Fields


COUNT: Final = """\
from pathlib import Path
import sys

source: Path = Path(sys.argv[1])
if not source.is_file():
    sys.exit("Choose a text file")
print(len(source.read_text(encoding="utf-8").split()))
"""
FORMAT: Final = """\
import sys
print(f"{sys.argv[1]} words in {sys.argv[2]}")
"""
POSITIVE: Final = """\
import sys
if not sys.stdin.read().strip().isdigit() or len(sys.argv) != 2:
    sys.exit("Expected a word count and one input")
"""
FILE_CHECK: Final = """\
from pathlib import Path
import sys
if not Path(sys.stdin.read()).is_file():
    sys.exit("Missing file")
"""


def folder_bytes(root: Path) -> dict[str, bytes]:
    return {file.relative_to(root).as_posix(): file.read_bytes() for file in root.rglob("*") if file.is_file()}


def label_steps(grouped: bool) -> list[Fields]:
    steps: list[Fields] = [
        {"id": "read", "script": "import sys\nprint(sys.argv[1])", "inputs": ["label"], "output": "raw",
         "next_step": "normalize"},
        {"id": "normalize", "inputs": ["raw"], "output": "clean", "next_step": "validate",
         "modules": {"labels": "def format_label(text: str) -> str:\n    return ' '.join(text.split()).upper()"},
         "script": "from shared.labels import format_label\nimport sys\nprint(format_label(sys.argv[1]))"},
        {"id": "validate", "script": "import sys\nprint(sys.argv[1])", "inputs": ["clean"], "output": "checked",
         "verify": "from shared.labels import format_label\nimport sys\n"
                   "if sys.argv[1] != format_label('morning walk') or sys.stdin.read() != sys.argv[1]:\n"
                   "    sys.exit('Unexpected label')", "next_step": "report"},
        {"id": "report", "script": "import sys\nprint('[' + sys.argv[1] + ']', end='  ')", "inputs": ["checked"]},
    ]
    if grouped:
        steps[1]["section"] = {"name": "Format", "count": 1}
        steps[2]["section"] = {"name": "Quality", "count": 1}
    return steps


def label_suite() -> TestSuite:
    return {"tests": [{"name": "Private label test", "case": {
        "inputs": {"label": "morning   walk"},
        "steps": {"read": [{"script": "real"}], "normalize": [{"script": "real"}],
                  "validate": [{"script": "real", "check": "real"}], "report": [{"script": "real"}]},
        "expect": {"path": ["read", "normalize", "validate", "report"], "stdout": "[MORNING WALK]  ", "blocked": None},
    }}]}


class SkillLibrary(unittest.TestCase):
    def setUp(self) -> None:
        temp = TemporaryDirectory(prefix="Skill test ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.profile = self.base / "Profile"
        self.folder = self.base / "Library"
        self.folder.mkdir()
        self.location = f"folder:{self.folder}"
        self.library = Library(self.profile)
        self.library.configure(self.location)
        self.data: dict[str, object] = {"name": "Count words", "steps": [
            {"script": COUNT, "inputs": ["document"], "output": "count", "verify": POSITIVE},
            {"script": FORMAT, "inputs": ["count", "title"], "output": "summary"},
        ]}


@dataclass(frozen=True)
class SkillRun:
    base: Path
    skill: Path
    directory: Path

    def start(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return self.command("start", "--directory", str(self.directory), *args)

    def next(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return self.command("next", str(self.directory), *args)

    def tool(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return self.command("tool", str(self.directory), *args)

    def command(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return self.invoke(self.skill / "scripts/run.py", *args)

    def invoke(self, script: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
        temp = str(self.base)
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(script), *args],
            cwd=self.base,
            env=dict(os.environ, PATH="", LOCALAPPDATA=temp, TMP=temp, TEMP=temp, TMPDIR=temp),
            capture_output=True,
            timeout=10,
        )


class StandaloneSkill(SkillLibrary):
    def setUp(self) -> None:
        super().setUp()
        self.document = self.base / "Café & notes.txt"
        self.document.write_text("one\ntwo three 🍐", encoding="utf-8")
        self.copy = self.base / "Separate copy"
        self.run_dir = self.base / "Run folder"
        self.run_dir.mkdir()
        self.state = self.run_dir / "state.json"

    def _copy(self, data: dict[str, object]) -> SkillRun:
        saved = self.library.change("create", data)
        shutil.copytree(str(saved["destination"]), self.copy)
        shutil.rmtree(self.folder)
        shutil.rmtree(self.profile)
        return SkillRun(self.base, self.copy, self.run_dir)

    def _stdout(self, process: subprocess.CompletedProcess[bytes]) -> str:
        self.assertEqual(process.returncode, 0, process.stderr)
        return process.stdout.decode("utf-8").replace("\r\n", "\n")

    def _blocked(self, process: subprocess.CompletedProcess[bytes]) -> str:
        self.assertNotEqual(process.returncode, 0)
        message = process.stderr.decode("utf-8")
        self.assertTrue(message.startswith("BLOCKED:"), message)
        return message

    def _progress(self, index: int) -> dict[str, str]:
        state: State = json.loads(self.state.read_bytes())
        self.assertEqual(state["index"], index)
        self.assertIsInstance(state["values"], dict)
        return state["values"]
