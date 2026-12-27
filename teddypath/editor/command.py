import argparse
import logging
import os
from pathlib import Path
import sys

from ..runner import profile
from .folders import pick_folder
from .session import Editor
from .window import Window


class LaunchOptions(argparse.Namespace):
    pick_folder: str | None
    no_browser: bool
    no_update_check: bool
    resume_window: bool
    demo: bool


class EditorCommand:
    def run(self, argv: list[str], *, portable: bool) -> None:
        args = self._parse(argv, portable)
        try:
            self._launch(args)
        except (OSError, ValueError, KeyError) as error:
            self._report(args, str(error))
        except Exception:
            logging.exception("Unexpected TeddyPath startup failure")
            self._report(args, "Could not start TeddyPath.")

    def _parse(self, argv: list[str], portable: bool) -> LaunchOptions:
        parser = argparse.ArgumentParser(epilog="Use skills --help for local skill authoring.")
        parser.add_argument("--pick-folder", nargs="?", const="library", choices=["library", "export"],
                            help=argparse.SUPPRESS)
        parser.add_argument("--no-browser", action="store_true")
        parser.add_argument("--no-update-check", action="store_true", help="Disable update checks for this session.")
        parser.add_argument("--resume-window", action="store_true", help=argparse.SUPPRESS)
        parser.add_argument("--demo", action="store_true", help="Run the CSV demo from a source checkout.")
        args = parser.parse_args(argv, namespace=LaunchOptions())
        if args.demo and portable:
            parser.error("Use the source checkout to run the demo.")

        return args

    def _launch(self, args: LaunchOptions) -> None:
        if args.pick_folder:
            pick_folder(args.pick_folder == "export")
            return

        headless = args.no_browser or args.resume_window
        if args.demo:
            self._demo(headless)
            return

        editor = self._editor(args)
        try:
            with Window(editor) as window:
                window.run(headless)
        finally:
            editor.close()

    def _demo(self, headless: bool) -> None:
        from examples.demo.demo import Demo

        demo = Demo()
        try:
            with Window(demo) as window:
                window.run(headless)
        finally:
            demo.close()

    def _editor(self, args: LaunchOptions) -> Editor:
        directory = profile()
        updates = None
        if not args.no_update_check:
            from ..updates import UpdateSession

            updates = UpdateSession(Path(sys.argv[0]), directory, restart=not args.no_browser)

        editor = Editor(directory, updates)
        if args.resume_window:
            # Confirm that the replacement can render before announcing its address
            editor.html()

        return editor

    def _report(self, args: LaunchOptions, message: str) -> None:
        if sys.stderr or os.name != "nt" or args.pick_folder or args.resume_window:
            raise SystemExit(message)

        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, "TeddyPath", 0x10)
