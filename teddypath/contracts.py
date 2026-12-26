"""Shared contracts for TeddyPath application use cases."""
from dataclasses import dataclass
from typing import Generic, Protocol, TypeAlias, TypeVar


_Request = TypeVar("_Request", contravariant=True)
_Output = TypeVar("_Output", covariant=True)


@dataclass(frozen=True)
class Success(Generic[_Output]):
    value: _Output


@dataclass(frozen=True, slots=True)
class Failure:
    reason: str
    cause: ValueError | OSError | None = None

    @classmethod
    def from_error(cls, error: ValueError | OSError) -> "Failure":
        # Retain a field-specific problem or filesystem error for the interface that owns it
        return cls(str(error), error)


Result: TypeAlias = Success[_Output] | Failure


class UseCase(Protocol[_Request, _Output]):
    """Perform one operation and return expected failures to the caller."""

    def Execute(self, request: _Request, /) -> Result[_Output]: ...
