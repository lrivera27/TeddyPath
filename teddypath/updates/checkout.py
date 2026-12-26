"""Identify an official source checkout for the editor and local packager."""
from pathlib import Path
import subprocess

from ..package import ENTRY, PACKAGE
from ..shared.files import linked
from .git import PROJECT, REVISION, UpdateError, git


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


def build_revision(root: Path) -> str:
    """Keep modified and Git-free builds unstamped."""
    try:
        revision = source_revision(root)

        if not revision:
            return ""

        changes = git(root, "status", "--porcelain", "--untracked-files=all", "--", ENTRY, PACKAGE)
    except (OSError, subprocess.SubprocessError, UpdateError):
        return ""

    return "" if changes else revision
