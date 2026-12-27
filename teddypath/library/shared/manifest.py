"""Protect both the planned bytes and the directory structure of an installed skill."""
import hashlib
from pathlib import Path

from ...shared.files import linked


def matches(folder: Path, manifest: dict[str, str] | None) -> bool:
    if manifest is None or linked(folder) or not folder.is_dir():
        return False
    # Compare the entire tree, including otherwise empty extra directories.
    # Never follow paths supplied in a draft or a linked directory.
    expected = {parent.as_posix() for name in manifest for parent in Path(name).parents if parent != Path(".")}
    pending = [folder]
    seen: set[str] = set()
    while pending:
        for item in pending.pop().iterdir():
            relative = item.relative_to(folder).as_posix()
            if linked(item):
                return False
            if relative in expected and item.is_dir():
                pending.append(item)
                continue
            if relative not in manifest or not item.is_file():
                return False
            with item.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != manifest[relative]:
                    return False
            seen.add(relative)
    return seen == manifest.keys()
