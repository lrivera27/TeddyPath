"""Windowed source and zipapp entry point."""
import argparse
import os
from pathlib import Path
import sys

if not getattr(globals().get("__loader__"), "archive", None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from teddypath.editor import Editor
from teddypath.author import run
from teddypath.library import profile
from teddypath.updates import UpdateSession
from teddypath.window import Window, pick_folder


def _editor_window(offline: bool, restart: bool, resume: bool) -> Window:
    directory = profile()
    updates = None if offline else UpdateSession(Path(sys.argv[0]), directory, restart=restart)
    editor = Editor(directory, updates)
    if resume:
        editor.html()
    return Window(editor)


def main() -> None:
    if sys.argv[1:2] == ["skills"]:
        raise SystemExit(run(sys.argv[2:], prog=f"python {Path(sys.argv[0]).name} skills"))
    parser = argparse.ArgumentParser()
    parser.epilog = "Use skills --help for local skill authoring."
    parser.add_argument("--pick-folder", nargs="?", const="library", choices=["library", "export"], help=argparse.SUPPRESS)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--no-update-check", action="store_true", help="Disable update checks for this session.")
    parser.add_argument("--resume-window", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--demo", action="store_true", help="Run the CSV demo from a source checkout.")
    args = parser.parse_args()
    if args.pick_folder:
        pick_folder(args.pick_folder == "export")
        return
    if args.demo and getattr(globals().get("__loader__"), "archive", None):
        parser.error("Use the source checkout to run the demo.")
    if args.demo:
        from examples.demo.demo import Demo
        demo = Demo()
        window = Window(demo)
    else:
        window = _editor_window(args.no_update_check, not args.no_browser, args.resume_window)
    try:
        with window:
            window.run(args.no_browser or args.resume_window)
    finally:
        if args.demo:
            demo.close()


def _launch() -> None:
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        if sys.stderr or os.name != "nt" or "--pick-folder" in sys.argv or "--resume-window" in sys.argv:
            raise
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(error), "TeddyPath", 0x10)


if __name__ == "__main__":
    _launch()
