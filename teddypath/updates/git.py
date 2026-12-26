"""Run the installed Git with networking disabled unless explicitly requested."""
import os
from pathlib import Path
import re
import shutil
import subprocess
from typing import Final


PROJECT: Final = "https://github.com/lrivera27/TeddyPath"
REMOTE: Final = PROJECT + ".git"
TIP: Final = "refs/teddypath/latest"
REVISION: Final = re.compile("[0-9a-f]{40}")
NO_WINDOW: Final = getattr(subprocess, "CREATE_NO_WINDOW", 0)
LOCAL_SECONDS: Final = 8
FETCH_SECONDS: Final = 45
GIT_FAILURE: Final = "Could not complete the update. Check Git, your connection and folder permissions."


class UpdateError(ValueError):
    """An actionable failure safe for the editor to display."""


def git(root: Path, *args: str, protocol: str = "") -> str:
    executable = shutil.which("git")

    if not executable or not Path(executable).is_absolute():
        raise UpdateError("Git is unavailable. Install Git to check for updates.")

    if os.name == "nt" and not executable.lower().endswith(".exe"):
        raise UpdateError("Git is unavailable. Install Git to check for updates.")

    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
    env.update(GIT_ALLOW_PROTOCOL=protocol, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never",
               GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_PROTOCOL_FROM_USER="0")
    command = [
        executable, "--no-pager", "--no-replace-objects", "-c", "core.hooksPath=" + os.devnull,
        "-c", "core.fsmonitor=false", "-c", "credential.interactive=false", "-c", "core.askPass=",
        "-c", "http.followRedirects=false", "-c", "http.sslVerify=true", "-c", "fetch.fsckObjects=true", *args,
    ]
    timeout = FETCH_SECONDS if protocol else LOCAL_SECONDS
    result = subprocess.run(
        command, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        check=True, timeout=timeout, creationflags=NO_WINDOW,
    )

    return result.stdout.decode("utf-8", errors="replace").strip()
