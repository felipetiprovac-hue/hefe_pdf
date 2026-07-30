from __future__ import annotations

from collections.abc import Sequence
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QRectF, QSize
from PySide6.QtGui import QPainter
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPrintSupport import QPrinter

from hefe_pdf.config import VIRTUAL_PRINTER_NAME
from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    TextBoxElement,
)
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_page_service import PdfPageService
from hefe_pdf.services.virtual_printer_service import (
    VirtualPrinterError,
    ensure_virtual_printer_receiver_ready,
)
from hefe_pdf.utils.paths import new_preview_path, remove_private_temp_file


@dataclass(frozen=True, slots=True)
class PrintResult:
    pages_printed: int


class PdfPrintService:
    """Materializa o estado da sessao e o envia a um QPrinter configurado."""

    def __init__(self, page_service: PdfPageService | None = None) -> None:
        self._page_service = page_service or PdfPageService()

    def print_session(
        self,
        source: str | Path,
        printer: QPrinter,
        page_order: Sequence[int],
        rotations: dict[int, int],
        *,
        page_indexes: Sequence[int],
        text_boxes: Sequence[TextBoxElement] = (),
        images: Sequence[ImageElement] = (),
        shapes: Sequence[ShapeElement] = (),
        freehand: Sequence[FreehandElement] = (),
        visual_order: Sequence[str] = (),
    ) -> PrintResult:
        snapshot = self.create_session_snapshot(
            source,
            page_order,
            rotations,
            text_boxes=text_boxes,
            images=images,
            shapes=shapes,
            freehand=freehand,
            visual_order=visual_order,
        )
        try:
            return self.print_pdf_to_printer(
                snapshot,
                printer,
                page_indexes=page_indexes,
            )
        finally:
            remove_private_temp_file(snapshot)

    def print_pdf_to_printer(
        self,
        source: str | Path,
        printer: QPrinter,
        *,
        page_indexes: Sequence[int],
    ) -> PrintResult:
        if printer.printerName().casefold() == VIRTUAL_PRINTER_NAME.casefold():
            try:
                ensure_virtual_printer_receiver_ready()
            except VirtualPrinterError as error:
                raise PdfOperationError(
                    PdfErrorCode.VIRTUAL_PRINTER_UNAVAILABLE,
                    operation="print",
                ) from error
        return self.print_pdf(source, printer, page_indexes=page_indexes)

    def create_session_snapshot(
        self,
        source: str | Path,
        page_order: Sequence[int],
        rotations: dict[int, int],
        *,
        text_boxes: Sequence[TextBoxElement] = (),
        images: Sequence[ImageElement] = (),
        shapes: Sequence[ShapeElement] = (),
        freehand: Sequence[FreehandElement] = (),
        visual_order: Sequence[str] = (),
    ) -> Path:
        snapshot = new_preview_path()
        try:
            return self._page_service.write_pages(
                source,
                snapshot,
                tuple(page_order),
                dict(rotations),
                text_boxes=tuple(text_boxes),
                images=tuple(images),
                shapes=tuple(shapes),
                freehand=tuple(freehand),
                visual_order=tuple(visual_order),
                operation="print",
            )
        except PdfOperationError:
            remove_private_temp_file(snapshot)
            raise
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            remove_private_temp_file(snapshot)
            raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print") from error

    @classmethod
    def print_pdf(
        cls,
        source: str | Path,
        printer: QPrinter,
        *,
        page_indexes: Sequence[int],
    ) -> PrintResult:
        source_path = Path(source)
        document = QPdfDocument()
        painter = QPainter()
        try:
            load_error = document.load(str(source_path))
            if (
                load_error != QPdfDocument.Error.None_
                or document.status() != QPdfDocument.Status.Ready
            ):
                raise PdfOperationError(
                    PdfErrorCode.INVALID_PDF,
                    file_name=source_path.name,
                    operation="print",
                )

            pages = cls._normalize_pages(page_indexes, document.pageCount())
            if printer.pageOrder() == QPrinter.PageOrder.LastPageFirst:
                pages.reverse()
            if not pages or not painter.begin(printer):
                raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")

            for position, page_index in enumerate(pages):
                if position and not printer.newPage():
                    raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")
                cls._paint_page(document, page_index, printer, painter)

            if not painter.end():
                raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")
            if printer.printerState() in (
                QPrinter.PrinterState.Aborted,
                QPrinter.PrinterState.Error,
            ):
                raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")
            return PrintResult(pages_printed=len(pages))
        finally:
            if painter.isActive():
                with suppress(Exception):
                    painter.end()
            document.close()

    @staticmethod
    def _normalize_pages(page_indexes: Sequence[int], page_count: int) -> list[int]:
        pages: list[int] = []
        seen: set[int] = set()
        for value in page_indexes:
            page = int(value)
            if not 0 <= page < page_count or page in seen:
                continue
            seen.add(page)
            pages.append(page)
        return pages

    @staticmethod
    def _paint_page(
        document: QPdfDocument,
        page_index: int,
        printer: QPrinter,
        painter: QPainter,
    ) -> None:
        page_size = document.pagePointSize(page_index)
        if page_size.isEmpty():
            raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")

        printable = QRectF(printer.pageRect(QPrinter.Unit.DevicePixel))
        if printable.isEmpty():
            raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")

        render_dpi = max(72, min(300, printer.resolution()))
        render_size = QSize(
            max(1, round(page_size.width() * render_dpi / 72.0)),
            max(1, round(page_size.height() * render_dpi / 72.0)),
        )
        image = document.render(page_index, render_size)
        if image.isNull():
            raise PdfOperationError(PdfErrorCode.PRINT_FAILED, operation="print")

        scale = min(
            printable.width() / image.width(),
            printable.height() / image.height(),
        )
        target_width = image.width() * scale
        target_height = image.height() * scale
        target = QRectF(
            printable.x() + (printable.width() - target_width) / 2.0,
            printable.y() + (printable.height() - target_height) / 2.0,
            target_width,
            target_height,
        )
        painter.drawImage(target, image)
