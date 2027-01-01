"""Create a runnable example and a private workspace without changing the user's library."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory, mkdtemp
from typing import Final


HERE: Final = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from teddypath.library import Library
from teddypath.library.rebuild import rebuild_board
from teddypath.shared.files import use_utf8_for_output


def prepare() -> Path:
    board = rebuild_board((HERE / "skill.toml").read_text(encoding="utf-8"))
    root = Path(mkdtemp(prefix="TeddyPath build triage ")).resolve()
    workspace = root / "workspace"
    workspace.mkdir()
    shutil.copyfile(HERE / "builds.toml", workspace / "builds.toml")

    # Use the normal publisher in a disposable profile. Only the skill and sample workspace survive.
    with TemporaryDirectory() as profile:
        library = Library(Path(profile))
        library.configure("folder:" + str(root))
        library.change("create", dict(board))
    return root


def main() -> None:
    use_utf8_for_output()
    try:
        root = prepare()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print(root)


if __name__ == "__main__":
    main()
