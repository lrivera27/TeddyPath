"""Reconstruct releases without executing incoming code."""
from pathlib import Path
import stat
from typing import Final
from zipfile import BadZipFile, ZipFile
import zlib

from ..package import ENTRY, MAX_APP_BYTES, PACKAGE, app_file, package
from ..shared.files import linked
from .git import UpdateError, git


INVALID_ARCHIVE: Final = (ValueError, BadZipFile, KeyError, SyntaxError, EOFError, zlib.error)
ARCHIVE_FAILURE: Final = "Could not verify the app files. Try a newer release."


def read_app(entry: Path) -> bytes:
    info = entry.lstat()
    ordinary = stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not linked(entry)

    if not ordinary or info.st_size > MAX_APP_BYTES:
        raise UpdateError("Use an ordinary local copy of TeddyPath.pyzw to update.")

    return entry.read_bytes()


def release_archive(directory: Path, revision: str) -> bytes:
    snapshot = directory / "release.zip"
    git(directory, "archive", "--format=zip", "-0", "--output=" + str(snapshot), revision, "--", ENTRY, PACKAGE)
    files: dict[str, bytes] = {}

    with ZipFile(snapshot) as source:
        if sum(item.file_size for item in source.infolist()) > MAX_APP_BYTES:
            raise UpdateError("The release exceeds the portable app size limit.")

        for item in source.infolist():
            if not app_file(item.filename):
                continue

            mode = item.external_attr >> 16

            if (mode and not stat.S_ISREG(mode)) or item.filename in files:
                raise UpdateError("The release contains unexpected application files.")

            files[item.filename] = source.read(item)

    app = package(files, revision)

    if len(app) > MAX_APP_BYTES:
        raise UpdateError("The release exceeds the portable app size limit.")

    return app
