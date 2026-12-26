"""One portable app format for local builds and verified Git snapshots."""
import ast
from io import BytesIO
from pathlib import Path, PurePosixPath
from typing import Final
from zipfile import ZIP_DEFLATED, ZipFile


ENTRY: Final = "TeddyPath.pyw"
PACKAGE: Final = "teddypath"
MAX_APP_BYTES: Final = 16 * 1024 * 1024
REQUIRED: Final = {ENTRY, *(f"teddypath/{name}" for name in (
    "__init__.py", "editor.py", "definition.py", "library.py", "skills.py", "window.py", "runner.py",
    "history.py", "package.py", "releases.py", "updates.py", "index.html", "app.css", "app.js",
    "icon.png", "board.js", "history.js", "updates.js", "files.css", "files.js",
))}


def app_file(name: str) -> bool:
    path = PurePosixPath(name)
    if name == ENTRY:
        return True
    return (path.parent == PurePosixPath(PACKAGE) and path.as_posix() == name and "\\" not in name
            and path.suffix in {".py", ".html", ".css", ".js", ".png"})


def source_files(root: Path) -> dict[str, bytes]:
    names = [ENTRY, *(path.relative_to(root).as_posix() for path in (root / PACKAGE).iterdir())]
    return {name: (root / name).read_bytes() for name in names if app_file(name)}


def package(files: dict[str, bytes], revision: str) -> bytes:
    if not REQUIRED.issubset(files) or sum(map(len, files.values())) > MAX_APP_BYTES:
        raise ValueError("Missing or oversized application files.")
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.comment = revision.encode("ascii")
        for name, data in sorted(files.items()):
            if not app_file(name):
                raise ValueError("Unexpected application file.")
            if not name.endswith(".png"):
                data = data.replace(b"\r\n", b"\n")
            if name.endswith((".pyw", ".py")):
                ast.parse(data.decode("utf-8"), filename=name)
            archive.writestr("__main__.py" if name == ENTRY else name, data)
    return output.getvalue()
