from __future__ import annotations

import multiprocessing
import threading
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError


def _run_process_function(
    connection: Any,
    function: Callable[..., Any],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> None:
    """Execute a picklable callable and return only sanitized failures."""

    try:
        result = function(*args, **kwargs)
        response: tuple[object, ...] = ("succeeded", result)
    except PdfOperationError as error:
        response = (
            "pdf_error",
            error.code.value,
            error.file_name,
            error.operation,
        )
    except Exception:  # noqa: BLE001 - details must not cross the process boundary
        response = ("failed",)

    try:
        connection.send(response)
    finally:
        connection.close()


class WorkerSignals(QObject):
    succeeded = Signal(object)
    failed = Signal(object)
    finished = Signal()
    progress = Signal(int, int)


class FunctionWorker(QRunnable):
    """Run a plain service callable on a QThreadPool worker thread."""

    def __init__(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.function = function
        self.args = args
        self.kwargs = kwargs
        self.signals = WorkerSignals()
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        try:
            result = self.function(*self.args, **self.kwargs)
        except Exception as error:  # noqa: BLE001 - converted by the UI boundary
            self.signals.failed.emit(error)
        else:
            self.signals.succeeded.emit(result)
        finally:
            self.signals.finished.emit()


class ProcessFunctionWorker(FunctionWorker):
    """Run CPU-heavy Python work without competing with the Qt thread for the GIL."""

    @Slot()
    def run(self) -> None:
        context = multiprocessing.get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(
            target=_run_process_function,
            args=(sender, self.function, self.args, self.kwargs),
            daemon=True,
        )
        response: tuple[object, ...] = ("failed",)
        try:
            process.start()
            sender.close()
            response = receiver.recv()
        except (EOFError, OSError, RuntimeError, TypeError, ValueError):
            response = ("failed",)
        finally:
            receiver.close()
            sender.close()
            if process.pid is not None:
                process.join()

        try:
            result_type = response[0]
            if result_type == "succeeded":
                self.signals.succeeded.emit(response[1])
            elif result_type == "pdf_error":
                self.signals.failed.emit(
                    PdfOperationError(
                        PdfErrorCode(str(response[1])),
                        file_name=str(response[2]),
                        operation=str(response[3]),
                    )
                )
            else:
                self.signals.failed.emit(
                    PdfOperationError(PdfErrorCode.UNEXPECTED, operation="preview")
                )
        finally:
            self.signals.finished.emit()


class ProgressFunctionWorker(FunctionWorker):
    """Run a service callable with progress reporting and cooperative cancellation.

    The callable receives two keyword-only collaborators owned by the worker:
    ``progress_callback(completed, total)`` and ``is_cancelled()``. Cancellation
    never terminates the thread forcibly; the callable decides safe checkpoints and
    how to represent a cancelled operation.
    """

    def __init__(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> None:
        if "progress_callback" in kwargs or "is_cancelled" in kwargs:
            raise ValueError(
                "progress_callback e is_cancelled sao argumentos reservados pelo worker."
            )
        super().__init__(function, *args, **kwargs)
        self._cancel_event = threading.Event()

    @Slot()
    def cancel(self) -> None:
        """Request cancellation; the running callable observes it at its next checkpoint."""

        self._cancel_event.set()

    def _report_progress(self, completed: int, total: int) -> None:
        self.signals.progress.emit(int(completed), int(total))

    @Slot()
    def run(self) -> None:
        call_kwargs = dict(self.kwargs)
        call_kwargs["progress_callback"] = self._report_progress
        call_kwargs["is_cancelled"] = self._cancel_event.is_set
        try:
            result = self.function(*self.args, **call_kwargs)
        except Exception as error:  # noqa: BLE001 - converted by the UI boundary
            self.signals.failed.emit(error)
        else:
            self.signals.succeeded.emit(result)
        finally:
            self.signals.finished.emit()
