"""Windowed source and zipapp entry point."""
import argparse
import os
from pathlib import Path
import sys

if not getattr(globals().get("__loader__"), "archive", None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from teddypath.editor import Editor
from teddypath.library import profile
from teddypath.window import Window


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pick-folder", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--demo", action="store_true", help="Run the CSV demo from a source checkout.")
    args = parser.parse_args()
    if args.pick_folder:
        from tkinter import Tk, filedialog
        root = Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            path = filedialog.askdirectory(parent=root, mustexist=True, title="Choose your TeddyPath skills folder")
            if isinstance(path, str):
                sys.stdout.buffer.write(path.encode("utf-8"))
        finally:
            root.destroy()
        return
    if args.demo:
        if getattr(globals().get("__loader__"), "archive", None):
            parser.error("Use the source checkout to run the demo.")
        from examples.demo.demo import Demo
        demo = Demo()
        window = Window(demo)
    else:
        window = Window(Editor(profile()))
    try:
        with window:
            window.run(args.no_browser)
    finally:
        if args.demo:
            demo.close()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        if sys.stderr or os.name != "nt" or "--pick-folder" in sys.argv:
            raise
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(error), "TeddyPath", 0x10)
