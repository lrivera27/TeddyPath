from importlib.resources import files
from pathlib import Path

from .library import Library
from .window import choose_folder


class Editor:
    def __init__(self, directory: Path) -> None:
        self.library = Library(directory)

    def html(self) -> bytes:
        return files("teddypath").joinpath("index.html").read_bytes()

    def request(self, method: str, path: str, data: dict[str, object]) -> object:
        if method == "GET" and path == "/location":
            try:
                return {"saved": self.library.saved_location()}
            except (ValueError, OSError):
                return {"saved": None, "error": "Cannot read config.json. Choose a folder to replace it."}
        if method == "GET" and path == "/skills":
            folder = data.get("folder")
            if folder is not None and not isinstance(folder, str):
                raise ValueError("Invalid folder.")
            return self.library.browse(data.get("project"), folder)
        if method == "POST" and path == "/location":
            self.library.configure(data.get("project"))
            return {}
        if method == "POST" and path == "/choose-folder":
            return {"path": choose_folder()}
        if method == "POST" and path.startswith("/skill/"):
            return self.library.change(path.removeprefix("/skill/"), data)
        raise ValueError("Unknown action.")
