from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader

from hefe_pdf.services.pdf_export_service import CompressionResult
from hefe_pdf.ui.dialogs import (
    CompressPdfDialog,
    HeaderFooterDialog,
    PageNumberingDialog,
    PropertiesDialog,
    TextWatermarkDialog,
)
from hefe_pdf.ui.error_presenter import ErrorPresenter
from hefe_pdf.ui.main_window import MainWindow
from hefe_pdf.utils.paths import new_preview_path


def _wait_until_idle(qtbot, window: MainWindow) -> None:  # type: ignore[no-untyped-def]
    qtbot.waitUntil(
        lambda: (
            not window._opening
            and not window._saving
            and not window._numbering_pages
            and not window._workers
        ),
        timeout=15_000,
    )


def test_editing_tool_dialogs_offer_continue_or_save(qtbot, tmp_path: Path) -> None:
    destination = tmp_path / "resultado.pdf"
    dialogs = (
        TextWatermarkDialog(
            source_name="documento.pdf",
            initial_destination=destination,
        ),
        PageNumberingDialog(
            source_name="documento.pdf",
            page_count=3,
            initial_destination=destination,
        ),
        HeaderFooterDialog(
            source_name="documento.pdf",
            page_count=3,
            initial_destination=destination,
        ),
        PropertiesDialog(
            source_name="documento.pdf",
            page_count=3,
            file_size=1024,
            pdf_version="1.7",
            creator="",
            producer="",
            title="",
            author="",
            subject="",
            keywords="",
            initial_destination=destination,
        ),
        CompressPdfDialog(
            source_name="documento.pdf",
            initial_destination=destination,
        ),
    )

    for dialog in dialogs:
        qtbot.addWidget(dialog)
        assert dialog.continue_editing
        assert not dialog.browse_button.isEnabled()

        dialog.result_mode_combo.setCurrentIndex(1)

        assert not dialog.continue_editing
        assert dialog.browse_button.isEnabled()


def test_numbering_can_continue_editing_and_save_everything_at_the_end(
    qtbot,
    monkeypatch,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    original_bytes = sample_pdf.read_bytes()
    suggestion = tmp_path / "documento_numerado.pdf"
    final_path = tmp_path / "documento_final.pdf"
    preview_path = new_preview_path()
    window = MainWindow()
    shown_errors: list[object] = []
    monkeypatch.setattr(
        ErrorPresenter,
        "show",
        staticmethod(lambda _parent, error: shown_errors.append(error)),
    )
    qtbot.addWidget(window)
    window.show()
    try:
        window.open_pdf(sample_pdf)
        _wait_until_idle(qtbot, window)

        window._begin_page_numbering(
            sample_pdf,
            preview_path,
            start_number=1,
            position="bottom-center",
            number_format="Pagina {page}",
            page_numbers=(0, 1, 2),
            font_size=10,
            color="#1A2430",
            opacity=1.0,
            allow_replace=False,
            continue_editing=True,
            save_suggestion=suggestion,
        )
        _wait_until_idle(qtbot, window)

        assert not shown_errors
        assert window.session.source_path == preview_path
        assert window._working_source_path == preview_path
        assert window._working_save_suggestion == suggestion
        assert window.session.display_name == sample_pdf.name
        assert window.session.is_dirty
        assert "Pagina 1" in (PdfReader(preview_path).pages[0].extract_text() or "")

        window._focus_annotation_page(1)
        window.add_text_box()
        assert window.session.text_boxes[-1].source_page == 1

        window._begin_save(final_path, allow_replace=False)
        _wait_until_idle(qtbot, window)

        saved = PdfReader(final_path)
        assert "Pagina 1" in (saved.pages[0].extract_text() or "")
        assert "Texto" in (saved.pages[1].extract_text() or "")
        assert not window.session.is_dirty
        assert sample_pdf.read_bytes() == original_bytes

        window.close()
        qtbot.waitUntil(lambda: not preview_path.exists(), timeout=2_000)
    finally:
        window._opening = False
        window._saving = False
        window._numbering_pages = False
        window._close_progress()
        window.session.is_dirty = False
        window.close()


def test_all_editing_tool_results_can_be_adopted_for_continuation(
    qtbot,
    monkeypatch,
    tmp_path: Path,
) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    adopted: list[tuple[Path, Path, str]] = []

    def capture_adoption(
        result_path: Path,
        *,
        save_suggestion: Path,
        title: str,
        **_messages: str,
    ) -> None:
        adopted.append((result_path, save_suggestion, title))

    monkeypatch.setattr(window, "_adopt_tool_result", capture_adoption)

    operations = (
        (
            window._on_text_watermark_succeeded,
            tmp_path / "marca-temporaria.pdf",
            tmp_path / "marca.pdf",
        ),
        (
            window._on_page_numbering_succeeded,
            tmp_path / "numeracao-temporaria.pdf",
            tmp_path / "numerado.pdf",
        ),
        (
            window._on_header_footer_succeeded,
            tmp_path / "cabecalho-temporario.pdf",
            tmp_path / "cabecalho.pdf",
        ),
        (
            window._on_metadata_update_succeeded,
            tmp_path / "metadados-temporarios.pdf",
            tmp_path / "metadados.pdf",
        ),
    )
    for handler, result, suggestion in operations:
        handler(result, continue_editing=True, save_suggestion=suggestion)

    compression_path = tmp_path / "compactacao-temporaria.pdf"
    compression_suggestion = tmp_path / "compactado.pdf"
    window._on_compress_pdf_succeeded(
        CompressionResult(
            destination=compression_path,
            source_size=20_000,
            candidate_size=10_000,
            published=True,
        ),
        continue_editing=True,
        save_suggestion=compression_suggestion,
    )

    assert [item[0] for item in adopted] == [
        *(item[1] for item in operations),
        compression_path,
    ]
    assert [item[1] for item in adopted] == [
        *(item[2] for item in operations),
        compression_suggestion,
    ]
