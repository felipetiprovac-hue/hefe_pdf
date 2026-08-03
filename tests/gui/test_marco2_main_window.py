from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QMessageBox

from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.ui.error_presenter import ErrorPresenter
from hefe_pdf.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot) -> MainWindow:  # type: ignore[no-untyped-def]
    widget = MainWindow()
    qtbot.addWidget(widget)
    widget.show()
    qtbot.wait(50)
    yield widget

    if widget.session.is_active:
        # Prevent a modal discard prompt during pytest-qt cleanup. Every test has
        # already asserted the dirty state that matters before reaching this point.
        widget.session.is_dirty = False
    widget.close()


def wait_until_idle(qtbot, window: MainWindow, *, timeout: int = 15_000) -> None:  # type: ignore[no-untyped-def]
    qtbot.waitUntil(
        lambda: (
            not window._opening
            and not window._saving
            and not window._editing
            and not window._extracting
            and not window._workers
        ),
        timeout=timeout,
    )


def open_and_wait(qtbot, window: MainWindow, path: Path) -> None:  # type: ignore[no-untyped-def]
    window.open_pdf(path)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=10_000)
    wait_until_idle(qtbot, window)


def page_texts(path: Path) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(path).pages]


def test_navigation_preserves_multiple_page_selection(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)
    window.editor_view.thumbnails.set_selected_pages({0, 2}, current_page=0)
    window._on_thumbnail_selection_changed({0, 2})

    window.go_to_page(1)
    qtbot.waitUntil(
        lambda: window.editor_view.pdf_view.pageNavigator().currentPage() == 1,
        timeout=5_000,
    )

    assert window.session.selected_pages == {0, 2}
    assert window.editor_view.thumbnails.selected_page_indices() == [0, 2]
    assert window.rotate_left_action.isEnabled()
    assert window.extract_pages_action.isEnabled()


def test_page_selection_actions_use_human_page_numbers(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)

    window.select_even_pages_action.trigger()
    assert window.session.selected_pages == {1}
    assert window.editor_view.thumbnails.selected_page_indices() == [1]

    window.select_odd_pages_action.trigger()
    assert window.session.selected_pages == {0, 2}
    assert window.editor_view.thumbnails.selected_page_indices() == [0, 2]

    window.select_all_pages_action.trigger()
    assert window.session.selected_pages == {0, 1, 2}
    assert window.editor_view.thumbnails.selected_page_indices() == [0, 1, 2]


def test_rotation_materializes_preview_without_touching_source(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    original_bytes = sample_pdf.read_bytes()
    open_and_wait(qtbot, window, sample_pdf)
    original_document = window._document

    window._on_thumbnail_selection_changed({1})
    window.rotate_right()
    wait_until_idle(qtbot, window)

    preview_path = window._active_preview_path
    assert preview_path is not None
    assert preview_path.exists()
    assert preview_path != sample_pdf
    assert window._document is not original_document
    assert window._document.status() == QPdfDocument.Status.Ready
    assert window.editor_view.pdf_view.document() is window._document
    assert window.session.rotations == {1: 90}
    assert window.windowTitle().startswith("* ")
    assert PdfReader(preview_path).pages[1].rotation == 90
    assert sample_pdf.read_bytes() == original_bytes

    window.undo()
    wait_until_idle(qtbot, window)

    assert window.session.rotations == {}
    assert not window.session.is_dirty
    assert not window.windowTitle().startswith("* ")
    qtbot.waitUntil(lambda: not preview_path.exists(), timeout=2_000)
    assert sample_pdf.read_bytes() == original_bytes


def test_failed_preview_rolls_back_session_and_keeps_active_document(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    shown_errors: list[PdfOperationError] = []
    open_and_wait(qtbot, window, sample_pdf)
    active_document = window._document

    def fail_preview(*_args: object, **_kwargs: object) -> Path:
        raise PdfOperationError(PdfErrorCode.DISK_FULL, operation="preview")

    monkeypatch.setattr(window.page_service, "write_pages", fail_preview)
    monkeypatch.setattr(
        ErrorPresenter,
        "show",
        staticmethod(lambda _parent, error: shown_errors.append(error)),
    )
    window._on_thumbnail_selection_changed({1})
    state_before = window.session.create_checkpoint()

    window.rotate_right()
    wait_until_idle(qtbot, window)

    assert window.session.create_checkpoint() == state_before
    assert window._document is active_document
    assert window.editor_view.pdf_view.document() is active_document
    assert window._active_preview_path is None
    assert window._pending_preview_path is None
    assert shown_errors and shown_errors[-1].code == PdfErrorCode.DISK_FULL
    assert window.status_message.text() == "Não foi possível aplicar a alteração."


def test_closing_window_releases_and_removes_active_preview(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)
    window.rotate_right()
    wait_until_idle(qtbot, window)
    preview_path = window._active_preview_path
    assert preview_path is not None and preview_path.exists()

    window.session.is_dirty = False
    window.close()

    qtbot.waitUntil(lambda: not preview_path.exists(), timeout=2_000)
    assert window.editor_view.pdf_view.document() is None


def test_delete_then_undo_and_redo_rebuilds_real_preview(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    questions: list[str] = []

    def confirm_delete(
        _title: str,
        message: str,
        *_args: object,
    ) -> QMessageBox.StandardButton:
        questions.append(str(message))
        return QMessageBox.StandardButton.Yes

    open_and_wait(qtbot, window, sample_pdf)
    monkeypatch.setattr(window, "_ask_question", confirm_delete)
    window._on_thumbnail_selection_changed({1})

    window.delete_selected_pages()
    wait_until_idle(qtbot, window)

    assert questions and "1 página selecionada" in questions[-1]
    assert window.session.page_order == [0, 2]
    assert window.session.page_count == 2
    assert window._document.pageCount() == 2
    assert ["1" in text for text in page_texts(window._active_preview_path)] == [True, False]
    assert "3" in page_texts(window._active_preview_path)[1]

    window.undo()
    wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 1, 2]
    assert window._document.pageCount() == 3
    assert window.redo_action.isEnabled()

    window.redo()
    wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 2]
    assert window._document.pageCount() == 2
    assert window.undo_action.isEnabled()

    # Return to the saved identity state so teardown never needs a discard dialog.
    window.undo()
    wait_until_idle(qtbot, window)
    assert not window.session.is_dirty


def test_reorder_handler_uses_stable_page_ids_and_can_undo(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)

    window._on_pages_reordered([2, 0, 1], {2, 0})
    wait_until_idle(qtbot, window)

    assert window.session.page_order == [2, 0, 1]
    assert window.session.selected_pages == {0, 1}
    assert window.session.selected_source_pages == [2, 0]
    reordered_texts = page_texts(window._active_preview_path)
    assert "3" in reordered_texts[0]
    assert "1" in reordered_texts[1]
    assert "2" in reordered_texts[2]

    window.undo()
    wait_until_idle(qtbot, window)

    assert window.session.page_order == [0, 1, 2]
    assert window.session.selected_pages == {0}
    assert not window.session.is_dirty


def test_reorder_preview_keeps_thumbnail_panel_responsive(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)

    try:
        window._editing = True
        window._nonblocking_preview = True
        window._preview_preserve_thumbnails = True
        window.editor_view.thumbnails.apply_page_id_order([2, 0, 1], {2})
        window._update_action_state()

        assert not window._is_busy
        assert window.editor_view.thumbnails._reordering_enabled
        assert window.editor_view.thumbnails.page_ids_in_order() == [2, 0, 1]
    finally:
        window._discard_preview_document()
        window._editing = False
        window._nonblocking_preview = False
        window._preview_preserve_thumbnails = False
        window._edit_checkpoint = None


def test_extract_keeps_session_and_active_document_unchanged(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "páginas extraídas.pdf"
    open_and_wait(qtbot, window, sample_pdf)

    window._on_thumbnail_selection_changed({2})
    window.rotate_right()
    wait_until_idle(qtbot, window)
    window._on_thumbnail_selection_changed({0, 2})

    state_before = (
        tuple(window.session.page_order),
        dict(window.session.rotations),
        set(window.session.selected_pages),
        tuple(window.session.undo_stack),
        tuple(window.session.redo_stack),
        window.session.is_dirty,
        window.session.save_destination,
        window._active_preview_path,
        window._document,
    )

    window._begin_extract(destination, allow_replace=False)
    wait_until_idle(qtbot, window)

    state_after = (
        tuple(window.session.page_order),
        dict(window.session.rotations),
        set(window.session.selected_pages),
        tuple(window.session.undo_stack),
        tuple(window.session.redo_stack),
        window.session.is_dirty,
        window.session.save_destination,
        window._active_preview_path,
        window._document,
    )
    assert state_after == state_before
    assert window.editor_view.pdf_view.document() is window._document
    extracted = PdfReader(destination)
    assert len(extracted.pages) == 2
    assert "1" in (extracted.pages[0].extract_text() or "")
    assert "3" in (extracted.pages[1].extract_text() or "")
    assert extracted.pages[1].rotation == 90

    window.undo()
    wait_until_idle(qtbot, window)
    assert not window.session.is_dirty


def test_save_after_edits_preserves_original_and_current_structure(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "estrutura salva.pdf"
    original_bytes = sample_pdf.read_bytes()
    open_and_wait(qtbot, window, sample_pdf)

    # Source page 0 remains selected by stable ID after moving to logical position 1.
    window._on_pages_reordered([2, 0, 1], {0})
    wait_until_idle(qtbot, window)
    assert window.session.selected_pages == {1}

    window.rotate_right()
    wait_until_idle(qtbot, window)
    assert window.session.rotations == {0: 90}

    window._begin_save(destination, allow_replace=False)
    wait_until_idle(qtbot, window)

    saved = PdfReader(destination)
    assert len(saved.pages) == 3
    assert "3" in (saved.pages[0].extract_text() or "")
    assert "1" in (saved.pages[1].extract_text() or "")
    assert "2" in (saved.pages[2].extract_text() or "")
    assert saved.pages[1].rotation == 90
    assert sample_pdf.read_bytes() == original_bytes
    assert window.session.save_destination == destination
    assert not window.session.is_dirty
    assert not window.windowTitle().startswith("* ")
