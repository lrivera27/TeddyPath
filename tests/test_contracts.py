from dataclasses import dataclass
import unittest

from teddypath.contracts import Failure, Result, Success, UseCase


@dataclass(frozen=True)
class _SelectStep:
    steps: tuple[str, ...]
    index: int


class _ReadStepUseCase:
    def Execute(self, selection: _SelectStep) -> Result[str]:
        if not 0 <= selection.index < len(selection.steps):
            return Failure("Step unavailable.")

        return Success(selection.steps[selection.index])


class ContractTests(unittest.TestCase):
    def test_missing_step_returns_a_failure(self) -> None:
        # Arrange
        sut: UseCase[_SelectStep, str] = _ReadStepUseCase()
        missing = _SelectStep(("Choose a file",), 1)

        # Act
        result = sut.Execute(missing)

        # Assert
        self.assertEqual(result, Failure("Step unavailable."))

    def test_caller_can_retry_with_a_new_request(self) -> None:
        # Arrange
        sut: UseCase[_SelectStep, str] = _ReadStepUseCase()
        steps = ("Choose a file",)
        failed = sut.Execute(_SelectStep(steps, 1))

        # Act
        retried = sut.Execute(_SelectStep(steps, 0))

        # Assert
        self.assertIsInstance(failed, Failure)
        self.assertEqual(retried, Success("Choose a file"))

    def test_success_can_signal_completion_without_a_payload(self) -> None:
        # Arrange
        sut = Success[None]

        # Act
        result = sut(None)

        # Assert
        self.assertIsNone(result.value)

    def test_success_preserves_false(self) -> None:
        # Arrange
        sut = Success[bool]

        # Act
        result = sut(False)

        # Assert
        self.assertIs(result.value, False)

    def test_success_preserves_integer_zero(self) -> None:
        # Arrange
        sut = Success[int]

        # Act
        result = sut(0)

        # Assert
        self.assertIs(type(result.value), int)
        self.assertEqual(result.value, 0)

    def test_success_preserves_empty_text(self) -> None:
        # Arrange
        sut = Success[str]

        # Act
        result = sut("")

        # Assert
        self.assertEqual(result.value, "")
