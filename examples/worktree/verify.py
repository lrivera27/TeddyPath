"""Only release the path of a clean worktree on the requested branch and commit."""
from pathlib import Path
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
    target = Path(sys.argv[3]).resolve() / branch
    if sys.stdin.read() != str(target) or target.resolve() != target or not target.is_dir():
        sys.exit("Expected a worktree at " + str(target))
    if Path(git(target, "rev-parse", "--show-toplevel")) != target:
        sys.exit("The destination is not a worktree root.")
    common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    if git(target, *common) != git(repo, *common):
        sys.exit("The destination belongs to another repository.")
    if git(target, "branch", "--show-current") != branch:
        sys.exit("The destination is on another branch.")
    if git(target, "rev-parse", "HEAD") != git(repo, "rev-parse", "HEAD") or git(target, "status", "--porcelain"):
        sys.exit("Expected a clean worktree at the main commit. Existing work was left intact.")


if __name__ == "__main__":
    main()
