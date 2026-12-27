from io import TextIOWrapper
import json
from pathlib import Path
import stat
import sys
from uuid import uuid4


def use_utf8_for_output() -> None:
    # On Windows even a null device can report itself as a terminal with a legacy code page.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)


def linked(path: Path) -> bool:
    if path.is_symlink():
        return True

    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def write_json(file: Path, value: object) -> bytes:
    data = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    replace_bytes(file, data)
    return data


def replace_bytes(file: Path, data: bytes) -> None:
    file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temp = file.with_suffix(f".{uuid4()}.tmp")

    try:
        temp.write_bytes(data)
        temp.replace(file)
    finally:
        temp.unlink(missing_ok=True)
