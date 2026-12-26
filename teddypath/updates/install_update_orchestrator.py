from dataclasses import dataclass
from pathlib import Path

from ..contracts import Failure, Result
from .install.advance_checkout import AdvanceCheckoutRequest, AdvanceCheckoutUseCase
from .install.prepare_release import PrepareReleaseRequest, PrepareReleaseUseCase
from .install.replace_portable import ReplacePortableRequest, ReplacePortableUseCase


@dataclass(frozen=True, slots=True)
class InstallUpdateRequest:
    release: PrepareReleaseRequest
    entry: Path
    archive: bytes | None
    restart: bool


@dataclass(frozen=True, slots=True)
class InstallUpdateOrchestrator:
    prepare_release: PrepareReleaseUseCase
    advance_checkout: AdvanceCheckoutUseCase
    replace_portable: ReplacePortableUseCase

    def Orchestrate(self, request: InstallUpdateRequest) -> Result[str | None]:
        # Validate the complete release while the original application remains intact
        app = self.prepare_release.Execute(request.release)

        if isinstance(app, Failure):
            return app

        if request.archive is None:
            checkout = AdvanceCheckoutRequest(
                request.entry, request.release.directory, request.release.current, request.release.latest, request.restart,
            )

            # Advance the original checkout without overwriting local changes
            return self.advance_checkout.Execute(checkout)

        replacement = ReplacePortableRequest(request.entry, request.archive, app.value, request.restart)

        # Install the verified archive with rollback on startup failure
        return self.replace_portable.Execute(replacement)
