from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from PySide6.QtCore import QThreadPool
from PySide6.QtPrintSupport import QPrinter

import hefe_pdf.services.pdf_print_service as print_service_module
from hefe_pdf.config import VIRTUAL_PRINTER_NAME
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_print_service import PdfPrintService, PrintResult
from hefe_pdf.services.virtual_printer_service import VirtualPrinterError
from hefe_pdf.utils.workers import FunctionWorker


def _create_pdf(path: Path, page_count: int) -> Path:
    writer = PdfWriter()
    for index in range(page_count):
        writer.add_blank_page(width=400 + index * 10, height=600)
    with path.open("wb") as stream:
        writer.write(stream)
    return path


def test_print_session_renders_selected_pages_to_configured_printer(
    qtbot,  # type: ignore[no-untyped-def]
    tmp_path: Path,
) -> None:
    source = _create_pdf(tmp_path / "origem.pdf", 3)
    output = tmp_path / "impresso.pdf"
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(output))
    printer.setResolution(144)

    results: list[object] = []
    failures: list[object] = []
    worker = FunctionWorker(
        PdfPrintService().print_session,
        source,
        printer,
        (0, 1, 2),
        {},
        page_indexes=(1, 2),
    )
    worker.signals.succeeded.connect(results.append)
    worker.signals.failed.connect(failures.append)
    QThreadPool.globalInstance().start(worker)
    qtbot.waitUntil(lambda: bool(results or failures), timeout=10_000)

    assert not failures
    assert len(results) == 1
    result = results[0]
    assert isinstance(result, PrintResult)
    assert result.pages_printed == 2
    assert output.is_file()
    assert len(PdfReader(output).pages) == 2


class _VirtualPrinter:
    def printerName(self) -> str:  # noqa: N802
        return VIRTUAL_PRINTER_NAME


def test_virtual_printer_is_validated_before_job_submission(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    source = tmp_path / "snapshot.pdf"
    source.write_bytes(b"%PDF-test")
    validated: list[bool] = []
    service = PdfPrintService()
    monkeypatch.setattr(
        print_service_module,
        "ensure_virtual_printer_receiver_ready",
        lambda: validated.append(True),
    )
    monkeypatch.setattr(
        service,
        "print_pdf",
        lambda *_args, **_kwargs: PrintResult(pages_printed=1),
    )

    result = service.print_pdf_to_printer(
        source,
        _VirtualPrinter(),  # type: ignore[arg-type]
        page_indexes=(0,),
    )

    assert validated == [True]
    assert result.pages_printed == 1


def test_virtual_printer_job_is_blocked_when_receiver_cannot_start(
    monkeypatch,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    source = tmp_path / "snapshot.pdf"
    source.write_bytes(b"%PDF-test")
    service = PdfPrintService()

    def fail_validation() -> None:
        raise VirtualPrinterError("print_receiver_unavailable")

    monkeypatch.setattr(
        print_service_module,
        "ensure_virtual_printer_receiver_ready",
        fail_validation,
    )

    with pytest.raises(PdfOperationError) as raised:
        service.print_pdf_to_printer(
            source,
            _VirtualPrinter(),  # type: ignore[arg-type]
            page_indexes=(0,),
        )

    assert raised.value.code == PdfErrorCode.VIRTUAL_PRINTER_UNAVAILABLE
