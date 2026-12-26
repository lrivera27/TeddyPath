"""Dispatch the windowed checkout and the portable app."""
from pathlib import Path
import sys
from typing import Final


PORTABLE: Final = bool(getattr(globals().get("__loader__"), "archive", None))
if not PORTABLE:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from teddypath.shared.files import use_utf8_for_output


def main() -> None:
    use_utf8_for_output()
    if sys.argv[1:2] == ["skills"]:
        from teddypath.author.command import AuthorCommand

        prog = f"python {Path(sys.argv[0]).name} skills"
        raise SystemExit(AuthorCommand.create().run(sys.argv[2:], prog=prog))

    from teddypath.editor.command import EditorCommand

    EditorCommand().run(sys.argv[1:], portable=PORTABLE)


if __name__ == "__main__":
    main()
