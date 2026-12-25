"""Local app window shared by the editor and example."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Lock
from time import monotonic
from typing import Protocol
from urllib.parse import parse_qsl, urlsplit
import webbrowser


class Page(Protocol):
    def html(self) -> bytes: ...

    def request(self, method: str, path: str, data: dict[str, object]) -> object: ...


def choose_folder() -> str | None:
    # A separate interpreter keeps Tk on its main thread, including on macOS.
    launcher = str(Path(sys.argv[0]).resolve())
    result = subprocess.run([sys.executable, "-I", "-S", "-B", launcher, "--pick-folder"],
                            capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise ValueError("The folder picker requires Python's standard Tk support.")
    return result.stdout.decode("utf-8") or None


def open_window(url: str) -> None:
    if sys.platform == "win32":
        for relative in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
            for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
                base = os.environ.get(variable)
                if not base or not Path(base).is_absolute():
                    continue
                browser = Path(base) / relative
                if not browser.is_file():
                    continue
                try:
                    subprocess.Popen([str(browser), "--app=" + url], cwd=browser.parent,
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except OSError:
                    continue
    if not webbrowser.open(url):
        raise OSError("Could not open a local browser window.")


class Window(ThreadingHTTPServer):
    def __init__(self, page: Page) -> None:
        self.page = page
        self.token = secrets.token_urlsafe(32)
        self.lock = Lock()
        self.deadline = monotonic() + 90
        super().__init__(("127.0.0.1", 0), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = f"http://{self.host}/#{self.token}"
        self.timeout = 0.5

    def run(self, headless: bool) -> None:
        if headless:
            print(self.url, flush=True)
        else:
            open_window(self.url)
        while monotonic() < self.deadline or self.lock.locked():
            self.handle_request()


class Handler(BaseHTTPRequestHandler):
    server: Window

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _send(self, status: int, data: bytes, mime: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def _request(self) -> None:
        app = self.server
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != app.host or origin not in (None, "http://" + app.host):
            self._send(403, b"{}")
            return
        if self.command == "GET" and self.path == "/":
            self._send(200, app.page.html(), "text/html")
            return
        if self.headers.get("Authorization") != "Bearer " + app.token:
            self._send(401, b"{}")
            return
        try:
            url = urlsplit(self.path)
            data: dict[str, object] = dict(parse_qsl(url.query, keep_blank_values=True))
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 1_048_576:
                raise ValueError("Invalid request size.")
            if length:
                self.connection.settimeout(10)
                body: object = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError("Expected a JSON object.")
                data = body
            with app.lock:
                result: object = None
                if url.path not in ("/alive", "/close"):
                    result = app.page.request(self.command, url.path, data)
                app.deadline = monotonic() + (3 if url.path == "/close" else 180)
            self._send(200, json.dumps(result).encode())
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            self._send(400, json.dumps({"error": str(error)}).encode())

    do_GET = _request
    do_POST = _request
