"""Local app window shared by the editor and example."""
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import secrets
import subprocess
from threading import Lock
from time import monotonic
from typing import Final, Protocol
from urllib.parse import parse_qsl, urlsplit

from .browser import open_window


INITIAL_SECONDS: Final = 90
ALIVE_SECONDS: Final = 180
CLOSE_SECONDS: Final = 3
REQUEST_SECONDS: Final = 10
MAX_BODY_BYTES: Final = 1_048_576
# A test request carries a full board plus an independently limited JSON file.
# Escaping that file in the request envelope can double its size.
MAX_TEST_BODY_BYTES: Final = 4 * MAX_BODY_BYTES


class Page(Protocol):
    def html(self) -> bytes: ...

    def request(self, method: str, path: str, data: dict[str, object]) -> object: ...


class Window(ThreadingHTTPServer):
    def __init__(self, page: Page) -> None:
        self.page = page
        self.token = secrets.token_urlsafe(32)
        self.lock = Lock()
        self.deadline = monotonic() + INITIAL_SECONDS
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


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    body: bytes
    mime: str = "application/json"


class Handler(BaseHTTPRequestHandler):
    server: Window

    def log_message(self, format: str, *args: object) -> None:
        pass

    def _request(self) -> None:
        try:
            response = self._dispatch()
        except Exception:
            logging.exception("Unexpected editor request failure")
            response = Response(500, b'{"error":"Could not complete the editor request."}')

        self._send(response)

    do_GET = _request
    do_POST = _request

    def _send(self, response: Response) -> None:
        self.send_response(response.status)
        self.send_header("Content-Type", response.mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(response.body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src data:; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(response.body)

    def _data(self, path: str, query: str) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > MAX_TEST_BODY_BYTES:
            raise ValueError("Request too large.")
        if length > MAX_BODY_BYTES and path not in ("/mock/load", "/mock/store", "/mock/run", "/rebuild"):
            raise ValueError("Keep the request below 1 MiB.")
        if not length:
            return dict(parse_qsl(query, keep_blank_values=True))
        self.connection.settimeout(REQUEST_SECONDS)
        body: object = json.loads(self.rfile.read(length))
        if not isinstance(body, dict):
            raise ValueError("Expected a JSON object.")
        return body

    def _dispatch(self) -> Response:
        app = self.server
        origin = self.headers.get("Origin")
        if self.headers.get("Host") != app.host or origin not in (None, "http://" + app.host):
            return Response(403, b"{}")

        if self.command == "GET" and self.path == "/":
            return Response(200, app.page.html(), "text/html")

        if self.headers.get("Authorization") != "Bearer " + app.token:
            return Response(401, b"{}")

        try:
            url = urlsplit(self.path)
            data = self._data(url.path, url.query)
            with app.lock:
                result: object = None
                if url.path not in ("/alive", "/close"):
                    result = app.page.request(self.command, url.path, data)
                app.deadline = monotonic() + (CLOSE_SECONDS if url.path == "/close" else ALIVE_SECONDS)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            return Response(400, json.dumps({"error": str(error)}).encode("utf-8"))

        return Response(200, json.dumps(result).encode("utf-8"))
