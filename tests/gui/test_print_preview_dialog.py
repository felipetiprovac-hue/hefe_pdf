from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtPrintSupport import QPrinter

from hefe_pdf.services.pdf_print_service import PdfPrintService
from hefe_pdf.ui.dialogs.print_preview_dialog import PrintPreviewDialog


def test_page_modes_resolve_to_document_indexes() -> None:
    common = {
        "page_count": 6,
        "current_page": 2,
        "selected_pages": (0, 4),
    }

    assert PrintPreviewDialog.page_indexes_for("all", **common) == (0, 1, 2, 3, 4, 5)
    assert PrintPreviewDialog.page_indexes_for("current", **common) == (2,)
    assert PrintPreviewDialog.page_indexes_for("selection", **common) == (0, 4)
    assert PrintPreviewDialog.page_indexes_for(
        "range",
        expression="2-4, 6",
        **common,
    ) == (1, 2, 3, 5)


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        ("", "Informe ao menos"),
        ("4-2", "invertido"),
        ("1-3, 3", "mais de uma vez"),
        ("8", "não existe"),
    ],
)
def test_invalid_page_ranges_are_explained(expression: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        PrintPreviewDialog.page_indexes_for(
            "range",
            page_count=6,
            current_page=0,
            selected_pages=(),
            expression=expression,
        )


def test_preview_renders_pdf_and_updates_selected_pages(
    qtbot,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "preview-output.pdf"))
    dialog = PrintPreviewDialog(
        sample_pdf,
        PdfPrintService(),
        page_count=3,
        current_page=1,
        selected_pages=(0, 2),
        printer=printer,
    )
    qtbot.addWidget(dialog)
    dialog.show()

    qtbot.waitUntil(
        lambda: dialog._preview_valid and dialog.preview.pageCount() == 3,
        timeout=5_000,
    )
    current_index = dialog.pages_combo.findData("current")
    dialog.pages_combo.setCurrentIndex(current_index)
    qtbot.waitUntil(
        lambda: dialog._preview_valid and dialog.preview.pageCount() == 1,
        timeout=5_000,
    )

    assert dialog.page_indexes == (1,)
    assert dialog.page_label.text() == "Página 1 de 1"
    assert dialog.validation_label.property("state") == "ready"
