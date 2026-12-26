"""Only the official TeddyPath main branch can supply an update."""
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
from typing import Final
from zipfile import ZipFile

from .package import ENTRY, MAX_APP_BYTES, PACKAGE, app_file, package


PROJECT: Final = "https://github.com/lrivera27/TeddyPath"
REMOTE: Final = PROJECT + ".git"
TIP: Final = "refs/teddypath/latest"
REVISION: Final = re.compile("[0-9a-f]{40}")
NO_WINDOW: Final = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOCAL_SECONDS: Final = 8
FETCH_SECONDS: Final = 45
RECENT_BUILDS: Final = 32


class UpdateError(ValueError):
    """A message that is safe to display in the update dialog."""


def git(root: Path, *args: str, protocol: str = "") -> str:
    executable = shutil.which("git")
    if not executable or not Path(executable).is_absolute() or (os.name == "nt" and not executable.lower().endswith(".exe")):
        raise UpdateError("Git is unavailable. Install Git to check for updates.")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL=protocol, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never",
               GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_PROTOCOL_FROM_USER="0")
    result = subprocess.run(
        [executable, "--no-pager", "--no-replace-objects", "-c", "core.hooksPath=" + os.devnull,
         "-c", "core.fsmonitor=false", "-c", "credential.interactive=false", "-c", "core.askPass=",
         "-c", "http.followRedirects=false", "-c", "http.sslVerify=true", "-c", "fetch.fsckObjects=true", *args],
        cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        check=True, timeout=FETCH_SECONDS if protocol else LOCAL_SECONDS, creationflags=NO_WINDOW)
    return result.stdout.decode("utf-8", errors="replace").strip()


def source_revision(root: Path) -> str:
    metadata = root / ".git"
    if not metadata.is_dir() or linked(metadata):
        return ""
    url = git(root, "config", "--local", "--get", "remote.origin.url").lower().removesuffix(".git")
    if url not in (PROJECT.lower(), "git@github.com:lrivera27/teddypath"):
        return ""
    if git(root, "symbolic-ref", "--short", "HEAD") != "main":
        return ""
    revision = git(root, "rev-parse", "--verify", "HEAD")
    return revision if REVISION.fullmatch(revision) else ""


def linked(path: Path) -> bool:
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def build_revision(root: Path) -> str:
    """Never label local edits as the last published build. Packaging also works without Git."""
    try:
        revision = source_revision(root)
        if not revision or git(root, "status", "--porcelain", "--untracked-files=all", "--", ENTRY, PACKAGE):
            return ""
        return revision
    except (OSError, subprocess.SubprocessError, UpdateError):
        return ""


def fetch(directory: Path) -> str:
    git(directory, "init", "--bare", "--quiet", "--template=")
    if git(directory, "ls-remote", "--get-url", REMOTE) != REMOTE:
        raise UpdateError("Git redirected the update repository. Check your Git settings.")
    git(directory, "fetch", "--quiet", "--no-auto-gc", "--no-tags", "--no-recurse-submodules",
        "--no-write-fetch-head", REMOTE, "refs/heads/main:" + TIP, protocol="https")
    latest = git(directory, "rev-parse", "--verify", TIP + "^{commit}")
    if not REVISION.fullmatch(latest):
        raise UpdateError("Could not verify the published revision.")
    return latest


def candidate(directory: Path, revision: str) -> bytes:
    """Read regular files only. Never run an incoming build script or unpack paths onto disk."""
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
    return package(files, revision)


def matches(app: bytes, expected: bytes) -> bool:
    with ZipFile(BytesIO(app)) as installed, ZipFile(BytesIO(expected)) as release:
        if sorted(installed.namelist()) != sorted(release.namelist()):
            return False
        return all(installed.read(name) == release.read(name) for name in release.namelist())


def identify(directory: Path, app: bytes, revision: str) -> str:
    if revision:
        return revision if matches(app, candidate(directory, revision)) else ""
    history = git(directory, "rev-list", "--first-parent", f"--max-count={RECENT_BUILDS}", TIP)
    for commit in history.splitlines():
        try:
            expected = candidate(directory, commit)
        except (subprocess.CalledProcessError, ValueError, SyntaxError):
            continue
        if matches(app, expected):
            return commit
    return ""


def clean_main(root: Path, revision: str) -> None:
    if not revision or source_revision(root) != revision:
        raise UpdateError("Use the original TeddyPath main checkout. Reopen the app if its revision changed.")
    operations = ("index.lock", "MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD", "rebase-apply",
                  "rebase-merge", "sequencer", "BISECT_LOG")
    if any((root / ".git" / item).exists() for item in operations):
        raise UpdateError("Finish the Git operation in the TeddyPath checkout before updating.")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise UpdateError("TeddyPath has local edits. Commit or move them before updating. Nothing was overwritten.")


def advance(root: Path, directory: Path, current: str, latest: str) -> None:
    clean_main(root, current)
    git(root, "fetch", "--no-tags", "--no-auto-gc", "--no-write-fetch-head", "--no-recurse-submodules",
        str(directory), TIP, protocol="file")
    clean_main(root, current)
    git(root, "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", "--no-edit", latest)
    if git(root, "rev-parse", "--verify", "HEAD") != latest:
        raise UpdateError("Could not confirm the new checkout. Inspect main before retrying.")
    try:
        git(root, "update-ref", "refs/remotes/origin/main", latest, current)
    except (OSError, subprocess.SubprocessError):
        # Another Git client may have already advanced the tracking ref.
        return
