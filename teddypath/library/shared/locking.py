from contextlib import contextmanager
from pathlib import Path
import sys
from typing import Iterator


@contextmanager
def saving(profile: Path) -> Iterator[None]:
    # A folder switch and a save must not interleave across editor and CLI sessions.
    profile.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (profile / ".save.lock").open("a+b") as lock:
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Cannot lock the library. Wait for other saves to finish and retry.") from error
        yield
