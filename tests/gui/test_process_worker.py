from __future__ import annotations

from PySide6.QtCore import QThreadPool, QTimer

from hefe_pdf.utils.workers import ProcessFunctionWorker


def test_process_worker_keeps_qt_event_loop_responsive(qtbot) -> None:  # type: ignore[no-untyped-def]
    timer = QTimer()
    timer.setInterval(10)
    ticks: list[None] = []
    timer.timeout.connect(lambda: ticks.append(None))

    results: list[object] = []
    failures: list[object] = []
    worker = ProcessFunctionWorker(sum, range(50_000_000))
    worker.signals.succeeded.connect(results.append)
    worker.signals.failed.connect(failures.append)

    timer.start()
    QThreadPool.globalInstance().start(worker)
    qtbot.waitUntil(lambda: bool(results or failures), timeout=15_000)
    timer.stop()

    assert not failures
    assert results == [49_999_999 * 50_000_000 // 2]
    assert len(ticks) >= 5
