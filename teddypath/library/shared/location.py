from dataclasses import dataclass
import json
from pathlib import Path

from ...shared.files import linked


@dataclass(frozen=True, slots=True)
class LibraryFiles:
    directory: Path

    @property
    def config(self) -> Path:
        return self.directory / "config.json"

    @property
    def drafts(self) -> Path:
        return self.directory / "skill.json"


@dataclass(frozen=True, slots=True)
class Location:
    project: str
    root: Path


def location(value: object) -> Location:
    if not isinstance(value, str):
        raise ValueError("Choose a skills folder first.")
    exact = value.startswith("folder:")
    base = Path(value.removeprefix("folder:")) if value else Path.home()
    if not base.is_absolute() or str(base).startswith(("//", "\\\\")) or not base.is_dir() or linked(base):
        raise ValueError("Choose an existing local folder.")
    root = base if exact else base / ".claude" / "skills"
    if root.name != "skills" or root.parent.name != ".claude":
        return Location("folder:" + str(root), root)
    for path in (root.parent, root):
        if path.is_symlink() or (path.exists() and (linked(path) or not path.is_dir())):
            raise ValueError("Choose a regular skills directory.")
    base = root.parent.parent
    return Location("" if base == Path.home() else str(base), root)


def saved_location(config: Path) -> str | None:
    if not config.exists():
        return None
    data: object = json.loads(config.read_bytes())
    if not isinstance(data, dict):
        raise ValueError("Invalid folder configuration.")
    if data.get("type") == "personal":
        return ""
    path: object = data.get("path")
    if data.get("type") not in ("project", "folder") or not isinstance(path, str) or not path:
        raise ValueError("Choose a folder to replace the invalid configuration.")
    return ("folder:" if data["type"] == "folder" else "") + path
