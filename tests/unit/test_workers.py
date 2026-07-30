from __future__ import annotations

import threading
from collections.abc import Callable

import pytest
from PySide6.QtCore import QThreadPool

from hefe_pdf.utils.workers import FunctionWorker, ProgressFunctionWorker


def start_and_wait(qtbot, worker: FunctionWorker) -> None:  # type: ignore[no-untyped-def]
    with qtbot.waitSignal(worker.signals.finished, timeout=2_000):
        QThreadPool.globalInstance().start(worker)


def test_function_worker_keeps_existing_call_contract(qtbot) -> None:  # type: ignore[no-untyped-def]
    results: list[object] = []
    worker = FunctionWorker(lambda value, *, factor: value * factor, 3, factor=2)
    worker.signals.succeeded.connect(results.append)

    start_and_wait(qtbot, worker)

    assert results == [6]


def test_progress_worker_injects_collaborators_and_emits_progress(
    qtbot,
) -> None:  # type: ignore[no-untyped-def]
    results: list[object] = []
    progress: list[tuple[int, int]] = []

    def operation(
        value: int,
        *,
        progress_callback: Callable[[int, int], None],
        is_cancelled: Callable[[], bool],
    ) -> int:
        assert not is_cancelled()
        progress_callback(0, 2)
        progress_callback(1, 2)
        progress_callback(2, 2)
        return value * 2

    worker = ProgressFunctionWorker(operation, 4)
    worker.signals.progress.connect(lambda completed, total: progress.append((completed, total)))
    worker.signals.succeeded.connect(results.append)

    start_and_wait(qtbot, worker)

    assert progress == [(0, 2), (1, 2), (2, 2)]
    assert results == [8]


def test_progress_worker_exposes_cooperative_cancellation(
    qtbot,
) -> None:  # type: ignore[no-untyped-def]
    started = threading.Event()
    continue_operation = threading.Event()
    results: list[object] = []

    def operation(
        *,
        progress_callback: Callable[[int, int], None],
        is_cancelled: Callable[[], bool],
    ) -> bool:
        del progress_callback
        started.set()
        if not continue_operation.wait(timeout=1):
            raise TimeoutError("O teste nao liberou a operacao.")
        return is_cancelled()

    worker = ProgressFunctionWorker(operation)
    worker.signals.succeeded.connect(results.append)

    with qtbot.waitSignal(worker.signals.finished, timeout=2_000):
        QThreadPool.globalInstance().start(worker)
        assert started.wait(timeout=1)
        worker.cancel()
        continue_operation.set()

    assert results == [True]


def test_progress_worker_forwards_failures(qtbot) -> None:  # type: ignore[no-untyped-def]
    failures: list[object] = []

    def operation(
        *,
        progress_callback: Callable[[int, int], None],
        is_cancelled: Callable[[], bool],
    ) -> None:
        del progress_callback, is_cancelled
        raise RuntimeError("falha sintetica")

    worker = ProgressFunctionWorker(operation)
    worker.signals.failed.connect(failures.append)

    start_and_wait(qtbot, worker)

    assert len(failures) == 1
    assert isinstance(failures[0], RuntimeError)
    assert str(failures[0]) == "falha sintetica"


@pytest.mark.parametrize("reserved_name", ["progress_callback", "is_cancelled"])
def test_progress_worker_rejects_reserved_keyword(reserved_name: str) -> None:
    with pytest.raises(ValueError, match="argumentos reservados"):
        ProgressFunctionWorker(lambda **_kwargs: None, **{reserved_name: object()})
