from base64 import b64encode
from importlib.resources import files
import json
from pathlib import Path
from typing import TYPE_CHECKING

from ..library import Library
from ..library.rebuild import rebuild_board
from ..library.suites import SaveSuiteUseCase
from ..library.view import summary
from ..runner import ReadPlanUseCase, RunMockUseCase
from ..shared.files import write_json
from ..skills.definition import Problem, definition
from .folders import choose_folder
from .offline import OfflineSession

if TYPE_CHECKING:
    from ..updates import UpdateSession


class Editor:
    def __init__(self, directory: Path, updates: "UpdateSession | None" = None) -> None:
        self.library = Library(directory)
        self._appearance = directory / "appearance.json"
        self._updates = updates
        self._offline = OfflineSession(self.library, ReadPlanUseCase(), RunMockUseCase(), SaveSuiteUseCase())

    def close(self) -> None:
        self._offline.close()

    def html(self) -> bytes:
        resources = files("teddypath")
        page = resources.joinpath("index.html").read_bytes()
        page = page.replace(b"{{theme}}", self._theme().encode("ascii"))
        page = page.replace(b"{{icon}}", b64encode(resources.joinpath("icon.png").read_bytes()))
        for asset in ("app.css", "files.css", "board.js", "app.js", "files.js", "history.js", "updates.js"):
            page = page.replace(f"/* {asset} */".encode(), resources.joinpath(asset).read_bytes())
        return page

    def request(self, method: str, path: str, data: dict[str, object]) -> object:
        if path.startswith("/updates") and self._updates is None:
            return {"state": "offline"}
        if path.startswith("/updates") and self._updates is not None:
            return self._updates.request(method, path, data)
        if method == "GET" and path == "/location":
            return self._location()
        if method == "GET" and path == "/skills":
            return self._browse(data)
        if method != "POST":
            raise ValueError("Unknown action.")

        if path == "/theme":
            self._set_theme(data.get("theme"))
            return {}
        if path == "/location":
            self.library.configure(data.get("project"))
            return {}
        if path == "/choose-folder":
            return {"path": choose_folder(data.get("export") is True)}
        if path == "/plan":
            return self._plan(data)
        if path == "/rebuild":
            return rebuild_board(data.get("toml"))
        if path.startswith("/mock/"):
            return self._offline.request(path, data)
        if path.startswith("/skill/"):
            return self.library.change(path.removeprefix("/skill/"), data)

        raise ValueError("Unknown action.")

    def _theme(self) -> str:
        try:
            value: object = json.loads(self._appearance.read_bytes())
        except (OSError, ValueError):
            return "light"

        return "dark" if value == "dark" else "light"

    def _location(self) -> dict[str, object]:
        try:
            return {"saved": self.library.saved_location()}
        except (ValueError, OSError):
            return {"saved": None, "error": "Cannot read config.json. Choose a folder to replace it."}

    def _browse(self, data: dict[str, object]) -> dict[str, object]:
        folder = data.get("folder")
        if folder is not None and not isinstance(folder, str):
            raise ValueError("Invalid folder.")

        return self.library.browse(data.get("project"), folder)

    def _set_theme(self, theme: object) -> None:
        if theme not in ("light", "dark"):
            raise ValueError("Choose light or dark mode.")

        write_json(self._appearance, theme)

    def _plan(self, data: dict[str, object]) -> dict[str, object]:
        try:
            skill = definition(data)
            plan = self.library.plan(skill)
        except Problem as error:
            return {"error": str(error), "field": error.field, "step": error.step}

        return summary(plan)
