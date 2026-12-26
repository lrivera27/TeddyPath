"""Prepare a new branch from a clean main checkout. Never reset existing work."""
from pathlib import Path
import re
import subprocess
import sys


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8")
    if result.returncode:
        sys.exit(result.stderr.strip() or "Git failed.")
    return result.stdout.strip()


def main() -> None:
    repo = Path(sys.argv[1]).resolve(strict=True)
    branch = sys.argv[2]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", branch):
        sys.exit("Use a simple branch name, for example fix-123.")
    if Path(git(repo, "rev-parse", "--show-toplevel")) != repo:
        sys.exit("Supply the repository root.")
    if git(repo, "branch", "--show-current") != "main" or git(repo, "status", "--porcelain"):
        sys.exit("Start with a clean main checkout.")

    root = Path(sys.argv[3]).resolve()
    if root.is_relative_to(repo):
        sys.exit("Choose a worktree folder outside the main checkout.")
    target = root / branch
    if target.resolve() != target:
        sys.exit("The worktree location must not redirect elsewhere.")
    git(repo, "pull", "--ff-only", "origin", "main")
    if git(repo, "rev-parse", "HEAD") != git(repo, "rev-parse", "FETCH_HEAD"):
        sys.exit("Local main is ahead of origin. Resolve it before starting.")
    if not target.exists():
        git(repo, "worktree", "add", "-b", branch, str(target), "HEAD")
    print(target)


if __name__ == "__main__":
    main()
