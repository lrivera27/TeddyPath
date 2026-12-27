"""Manage a board's test suite and the single cancellable run in this editor window."""
from dataclasses import dataclass
import logging
from pathlib import Path
from queue import Empty
from threading import Event, Thread
from typing import TypedDict
from uuid import uuid4

from ..contracts import Failure as LibraryFailure
from ..library import Library
from ..library.suites import SaveSuiteRequest, SaveSuiteUseCase, read_suite, suite_file
from ..runner import (
    Failure, MockRequest, Plan, ReadPlanUseCase, RunMockUseCase, TestReport, TestSelection,
    TestSuite, mock_case, mock_template, read_mock, real_files,
)
from ..skills.definition import definition
from ..skills.plan_skill.plan_skill_use_case import SkillPlan


class Running(TypedDict):
    job: str
    current: str
    number: int
    total: int


class _Job:
    def __init__(self, request: MockRequest, run_mock: RunMockUseCase) -> None:
        self.request = request
        self._run_mock = run_mock
        self._report: TestReport | None = None
        self._error = "Could not finish the offline test."
        self._done = Event()
        self._current = ""
        self._number = 0
        self.id = uuid4().hex
        self.thread = Thread(target=self._run, name="TeddyPath offline test", daemon=False)

    def _run(self) -> None:
        try:
            # Run the reviewed selection with its own cancellation and progress signals.
            result = self._run_mock.Execute(self.request)
            if isinstance(result, Failure):
                self._error = result.reason
                return
            self._report = result.value
        except Exception:
            logging.exception("Unexpected offline test failure")
        finally:
            self._done.set()

    def status(self) -> Running | TestReport:
        if not self._done.is_set():
            return self._progress()
        if self._report is None:
            raise ValueError(self._error)
        return self._report

    def _progress(self) -> Running:
        while True:
            try:
                self._current = self.request.control.progress.get_nowait()
            except Empty:
                break
            self._number += 1
        return {"job": self.id, "current": self._current, "number": self._number,
                "total": len(self.request.selection.tests)}


@dataclass(frozen=True, slots=True)
class _Board:
    plan: Plan
    bundle: SkillPlan


class OfflineSession:
    def __init__(
        self, library: Library, read_plan: ReadPlanUseCase, run_mock: RunMockUseCase, save_suite: SaveSuiteUseCase,
    ) -> None:
        self._library = library
        self._read_plan = read_plan
        self._run_mock = run_mock
        self._save_suite = save_suite
        self._job: _Job | None = None

    def close(self) -> None:
        if self._job is None:
            return
        self._job.request.control.stop.set()
        self._job.thread.join()

    def request(self, path: str, data: dict[str, object]) -> object:
        if path in ("/mock/status", "/mock/stop"):
            return self._status(path, data.get("job"))
        if path not in ("/mock/template", "/mock/load", "/mock/run", "/mock/suite", "/mock/store"):
            raise ValueError("Unknown offline test action.")

        # Validate the current board exactly as publication would.
        board = self._board(data)
        if path == "/mock/template":
            return mock_template(board.plan)
        if path == "/mock/suite":
            return self._load(board.plan, data)
        if path == "/mock/store" and data.get("clear") is True:
            return self._store(data, {"tests": []})

        raw = data.get("mock")
        if not isinstance(raw, str):
            raise ValueError("Supply a mock JSON file.")
        selection = read_mock(board.plan, raw.encode("utf-8"))
        if path == "/mock/load":
            return selection.document
        if path == "/mock/store" and selection.single:
            raise ValueError("Save a suite of named tests.")
        if path == "/mock/store":
            return self._store(data, {"tests": selection.tests})
        return self._start(board, selection, data)

    def _board(self, data: dict[str, object]) -> _Board:
        # Use the same generated TOML that the standalone runner reads.
        bundle = self._library.plan(definition(data))
        # Expand the exact schedule in memory without changing the board.
        planned = self._read_plan.Execute(bundle.files["skill.toml"])
        if isinstance(planned, Failure):
            raise ValueError(planned.reason)
        return _Board(planned.value, bundle)

    def _file(self, data: dict[str, object]) -> Path:
        # Use the server's saved identity to keep tests separate across libraries and skills.
        board = self._library.test_board(data)
        return suite_file(self._library.file.parent, board["project"], board["id"])

    def _load(self, plan: Plan, data: dict[str, object]) -> dict[str, object]:
        stored = read_suite(self._file(data))
        rows = [self._row(plan, entry) for entry in stored.tests]
        return {"version": stored.version, "tests": rows}

    def _row(self, plan: Plan, entry: object) -> dict[str, object]:
        if not isinstance(entry, dict) or not isinstance(entry.get("name"), str) or "case" not in entry:
            raise ValueError("Invalid saved test. Check the local suite file.")
        # An edited skill can outgrow an old case. Keep it available for export or replacement.
        try:
            case = mock_case(plan, entry["case"])
        except ValueError as error:
            return {"name": entry["name"], "original": entry["case"], "problem": str(error)}
        return {"name": entry["name"], "case": case}

    def _store(self, data: dict[str, object], suite: TestSuite) -> dict[str, str]:
        request = SaveSuiteRequest(self._file(data), data.get("version"), suite)
        # Save test data only, keeping installation and skill history intact.
        saved = self._save_suite.Execute(request)
        if isinstance(saved, LibraryFailure):
            raise ValueError(saved.reason)
        return {"version": saved.value}

    def _start(self, board: _Board, selection: TestSelection, data: dict[str, object]) -> object:
        if self._job is not None and self._job.thread.is_alive():
            raise ValueError("An offline test is already running.")
        names = real_files(board.plan, selection)
        if names:
            return self._start_real(board, selection, data, names)

        request = MockRequest(board.plan, selection)
        if not selection.single:
            return self._launch(request)
        # Fully mocked tests never materialize files or require a saved skill.
        tested = self._run_mock.Execute(request)
        if isinstance(tested, Failure):
            raise ValueError(tested.reason)
        return tested.value

    def _start_real(
        self, board: _Board, selection: TestSelection, data: dict[str, object], names: list[str],
    ) -> Running | TestReport:
        if data.get("approved") != names:
            raise ValueError("Review and confirm the selected Python scripts and checks before running them.")
        # Only a current, explicitly saved local skill can supply executable files.
        saved = self._library.test_board(data)
        # Regenerate the trusted bundle independently of the incoming editor text.
        trusted = self._library.plan(saved)
        if trusted != board.bundle:
            raise ValueError("Save the current draft before running real Python.")
        return self._launch(MockRequest(board.plan, selection, trusted.files))

    def _launch(self, request: MockRequest) -> Running | TestReport:
        job = _Job(request, self._run_mock)
        job.thread.start()
        self._job = job
        return job.status()

    def _status(self, path: str, identity: object) -> Running | TestReport:
        if self._job is None or self._job.id != identity:
            raise ValueError("This test is no longer active.")
        if path == "/mock/stop":
            self._job.request.control.stop.set()
        return self._job.status()
