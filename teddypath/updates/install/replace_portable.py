from dataclasses import dataclass
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

from ...contracts import Failure, Result, Success
from ..archive import read_app
from ..git import UpdateError
from .restart import restart


@dataclass(frozen=True, slots=True)
class ReplacePortableRequest:
    entry: Path
    before: bytes
    after: bytes
    restart: bool


class ReplacePortableUseCase:
    def Execute(self, request: ReplacePortableRequest) -> Result[str | None]:
        # Publish only over the exact archive that opened this window
        replaced = self._replace(request.entry, request.before, request.after)

        if isinstance(replaced, Failure):
            return replaced

        if not request.restart:
            return Success(None)

        # Require a live replacement server before handing over the window
        address = restart(request.entry)

        if address is not None:
            return Success(address)

        # Roll back only if no other process changed the new copy
        restored = self._replace(request.entry, request.after, request.before)

        if isinstance(restored, Failure):
            return restored

        return Failure("Could not restart. Your previous app was restored.")

    def _replace(self, entry: Path, before: bytes, after: bytes) -> Result[None]:
        try:
            with TemporaryDirectory(dir=entry.parent, prefix=".teddypath-", ignore_cleanup_errors=True) as temp:
                staged = Path(temp) / entry.name
                staged.write_bytes(after)
                staged.chmod(stat.S_IMODE(entry.stat().st_mode))

                if read_app(entry) != before:
                    return Failure("This app changed on disk. Reopen it before updating.")

                staged.replace(entry)

                if read_app(entry) != after:
                    return Failure("The app changed during replacement. Inspect it before retrying.")
        except UpdateError as error:
            return Failure(str(error))
        except OSError:
            return Failure("Could not replace the portable app. Check folder permissions and retry.")

        return Success(None)
