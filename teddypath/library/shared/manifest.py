"""Protect both the planned bytes and the directory structure of an installed skill."""
import hashlib
from pathlib import Path

from ...shared.files import linked


def matches(folder: Path, manifest: dict[str, str] | None) -> bool:
    if manifest is None or linked(folder) or not folder.is_dir():
        return False
    # Compare the entire tree, including otherwise empty extra directories.
    # Never follow paths supplied in a draft or a linked directory.
    expected = {name.partition("/")[0] for name in manifest}
    if {item.name for item in folder.iterdir()} != expected:
        return False
    seen: set[str] = set()
    for item in folder.iterdir():
        if linked(item):
            return False
        for file in item.iterdir() if item.is_dir() else [item]:
            relative = file.relative_to(folder).as_posix()
            if relative not in manifest or not file.is_file() or linked(file):
                return False
            with file.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != manifest[relative]:
                    return False
            seen.add(relative)
    return seen == manifest.keys()
