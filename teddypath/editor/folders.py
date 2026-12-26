from pathlib import Path
import subprocess
import sys


def pick_folder(export: bool) -> None:
    from tkinter import Tk, filedialog
    title = "Choose a parent folder for the exported copy" if export else "Choose your TeddyPath skills folder"
    root = Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(parent=root, mustexist=True, title=title)
        if isinstance(path, str):
            sys.stdout.buffer.write(path.encode("utf-8"))
    finally:
        root.destroy()


def choose_folder(export: bool = False) -> str | None:
    # A separate interpreter keeps Tk on its main thread, including on macOS.
    launcher = str(Path(sys.argv[0]).resolve())
    mode = "export" if export else "library"
    result = subprocess.run([sys.executable, "-I", "-S", "-B", launcher, "--pick-folder", mode],
                            capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise ValueError("Couldn’t open the folder picker. It needs a desktop and Python’s Tk support.")
    return result.stdout.decode("utf-8") or None
