import os
from pathlib import Path
import subprocess
import sys
from typing import Iterator
import webbrowser


def open_window(url: str) -> None:
    for browser in _browsers():
        try:
            subprocess.Popen(
                [str(browser), "--app=" + url], cwd=browser.parent,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            continue

    if not webbrowser.open(url):
        raise OSError("Could not open a local browser window.")


def _browsers() -> Iterator[Path]:
    if sys.platform != "win32":
        return

    for relative in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
        for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(variable)
            if not base or not Path(base).is_absolute():
                continue

            browser = Path(base) / relative
            if browser.is_file():
                yield browser
