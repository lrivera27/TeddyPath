import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Final

ROOT: Final = Path(__file__).resolve().parent


class Demo:
    def __init__(self) -> None:
        self.stage = "start"
        self.run: TemporaryDirectory[str] | None = None

    def close(self) -> None:
        if self.run:
            self.run.cleanup()

    def html(self) -> bytes:
        return (ROOT / "index.html").read_bytes()

    def _advance(self, directory: Path, *args: str) -> str:
        runner = ROOT.parent / "duplicate-check" / "runner.py"
        process = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(runner), "next", str(directory), *args],
            capture_output=True, text=True, encoding="utf-8", timeout=35,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        if process.returncode:
            raise ValueError(process.stderr.strip())
        return process.stdout.strip()

    def request(self, method: str, path: str, data: dict[str, object]) -> object:
        sample = ROOT / "orders.csv"
        if method == "GET" and path == "/sample":
            return sample.read_text(encoding="utf-8")
        if method != "POST":
            raise ValueError("Unknown action.")
        if path == "/start":
            if self.run:
                self.run.cleanup()
            self.run = TemporaryDirectory(prefix="duplicate-demo-")
            directory = Path(self.run.name)
            runner = ROOT.parent / "duplicate-check" / "runner.py"
            output = subprocess.check_output(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(runner), "start", "--directory", str(directory)],
                text=True, encoding="utf-8", timeout=10, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            self.stage = "input"
            return {"stage": self.stage, "output": output.partition("\n")[2].strip()}
        if not self.run:
            raise ValueError("Start the example first.")
        directory = Path(self.run.name)
        if self.stage == "input" and path == "/missing":
            try:
                self._advance(directory)
            except ValueError as error:
                return {"stage": self.stage, "output": str(error), "blocked": True}
            raise ValueError("Missing input was accepted.")
        if self.stage == "input" and path == "/sample":
            output = self._advance(directory, str(sample))
            result: object = json.loads((directory / "state.json").read_bytes())["result"]
            self.stage = "report"
            return {"stage": self.stage, "output": output, "result": result}
        if self.stage == "report" and path == "/finish":
            output = self._advance(directory)
            self.stage = "done"
            return {"stage": self.stage, "output": output}
        raise ValueError("Restart the example to try again.")
