"""The replacement server announces a URL only after loading its editor."""
from pathlib import Path
import re
import subprocess
import sys
from threading import Thread, Timer
from typing import Final

from ..git import NO_WINDOW


STARTUP_SECONDS: Final = 15
ADDRESS_LIMIT_BYTES: Final = 256
LOCAL_ADDRESS: Final = re.compile(rb"http://127\.0\.0\.1:\d{1,5}/#[A-Za-z0-9_-]{43}")


def restart(entry: Path) -> str | None:
    command = [sys.executable, "-I", "-S", "-B", str(entry), "--resume-window"]

    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        return _address(process)
    except (OSError, subprocess.SubprocessError):
        return None


def _address(process: subprocess.Popen[bytes]) -> str | None:
    assert process.stdout is not None
    deadline = Timer(STARTUP_SECONDS, process.kill)

    try:
        deadline.start()
        address = process.stdout.readline(ADDRESS_LIMIT_BYTES).strip()

        if process.poll() is None and LOCAL_ADDRESS.fullmatch(address):
            Thread(target=process.wait, daemon=True, name="Replacement server").start()
            return address.decode("ascii")
    except (RuntimeError, OSError, subprocess.SubprocessError):
        # No handoff is possible without both a valid URL and a process watcher
        pass
    finally:
        deadline.cancel()
        process.stdout.close()

    process.kill()
    process.wait()
    return None
