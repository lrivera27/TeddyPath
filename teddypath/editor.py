from base64 import b64encode
from importlib.resources import files
from pathlib import Path

from .definition import Problem, definition
from .library import Library, summary
from .skills import build
from .updates import UpdateSession
from .window import choose_folder


def _folder(value: object) -> str | None:
    if value is None or isinstance(value, str):
        return value
    raise ValueError("Invalid folder.")


class Editor:
    def __init__(self, directory: Path, updates: UpdateSession | None = None) -> None:
        self.library = Library(directory)
        self.updates = updates

    def html(self) -> bytes:
        resources = files("teddypath")
        page = resources.joinpath("index.html").read_bytes()
        page = page.replace(b"{{theme}}", self.library.theme().encode("ascii"))
        page = page.replace(b"{{icon}}", b64encode(resources.joinpath("icon.png").read_bytes()))
        for asset in ("app.css", "files.css", "board.js", "app.js", "files.js", "history.js", "updates.js"):
            page = page.replace(f"/* {asset} */".encode(), resources.joinpath(asset).read_bytes())
        return page

    def request(self, method: str, path: str, data: dict[str, object]) -> object:
        if path.startswith("/updates"):
            if self.updates is None:
                return {"state": "offline"}
            return self.updates.request(method, path, data)
        if method == "POST" and path == "/theme":
            self.library.set_theme(data.get("theme"))
            return {}
        if method == "GET" and path == "/location":
            try:
                return {"saved": self.library.saved_location()}
            except (ValueError, OSError):
                return {"saved": None, "error": "Cannot read config.json. Choose a folder to replace it."}
        if method == "GET" and path == "/skills":
            return self.library.browse(data.get("project"), _folder(data.get("folder")))
        if method == "POST" and path == "/location":
            self.library.configure(data.get("project"))
            return {}
        if method == "POST" and path == "/choose-folder":
            return {"path": choose_folder(data.get("export") is True)}
        if method == "POST" and path == "/plan":
            try:
                return summary(build(definition(data)))
            except Problem as error:
                return {"error": str(error), "field": error.field, "step": error.step}
        if method == "POST" and path.startswith("/skill/"):
            return self.library.change(path.removeprefix("/skill/"), data)
        raise ValueError("Unknown action.")
