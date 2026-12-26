from dataclasses import dataclass

from ..contracts import Failure, Result
from .check.compare_release import CompareReleaseRequest, CompareReleaseUseCase, Release
from .check.fetch_main import FetchMainRequest, FetchMainUseCase


@dataclass(frozen=True, slots=True)
class CheckUpdateRequest:
    fetch: FetchMainRequest
    current: str
    archive: bytes | None


@dataclass(frozen=True, slots=True)
class CheckUpdateOrchestrator:
    fetch_main: FetchMainUseCase
    compare_release: CompareReleaseUseCase

    def Orchestrate(self, request: CheckUpdateRequest) -> Result[Release]:
        # Refresh main and guard the reviewed revision during installation
        latest = self.fetch_main.Execute(request.fetch)

        if isinstance(latest, Failure):
            return latest

        comparison = CompareReleaseRequest(request.fetch.directory, request.current, latest.value, request.archive)

        # Identify the running build and determine if it can advance
        return self.compare_release.Execute(comparison)
