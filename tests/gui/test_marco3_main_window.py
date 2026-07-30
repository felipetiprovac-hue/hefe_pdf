from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from threading import Event

import pytest
from pypdf import PdfReader
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QProgressBar, QPushButton

import hefe_pdf.ui.main_window as main_window_module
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
        widget.session.is_dirty = False
    widget.close()


def wait_until_idle(qtbot, window: MainWindow, *, timeout: int = 15_000) -> None:  # type: ignore[no-untyped-def]
    qtbot.waitUntil(lambda: not window._is_busy and not window._workers, timeout=timeout)


def open_and_wait(qtbot, window: MainWindow, path: Path) -> None:  # type: ignore[no-untyped-def]
    window.open_pdf(path)
    qtbot.waitUntil(lambda: window.session.is_active, timeout=10_000)
    wait_until_idle(qtbot, window)


def test_marco3_actions_follow_document_and_busy_state(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    assert window.merge_pdfs_action.isEnabled()
    assert not window.home_view.merge_button.isVisible()
    assert not window.home_view.split_button.isVisible()
    assert window.home_view.images_to_pdf_button.isEnabled()
    assert window.home_view.pdf_to_images_button.isEnabled()
    assert not window.split_pdf_action.isEnabled()

    open_and_wait(qtbot, window, sample_pdf)

    assert window.merge_pdfs_action.isEnabled()
    assert window.split_pdf_action.isEnabled()


def test_merge_button_explains_page_selection_scope(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    class RejectedMergeDialog:
        def __init__(self, *_args, **_kwargs) -> None:
            self.ordered_paths = ()
            self.insert_separator_pages = False

        @staticmethod
        def exec() -> QDialog.DialogCode:
            return QDialog.DialogCode.Rejected

    monkeypatch.setattr(main_window_module, "MergePdfDialog", RejectedMergeDialog)
    open_and_wait(qtbot, window, sample_pdf)
    window.select_odd_pages_action.trigger()

    window.show_merge_dialog()

    assert window.status_message.text() == (
        "Juntar combina arquivos PDF inteiros; para usar páginas selecionadas, use Separar."
    )


def test_merge_worker_can_insert_separator_without_changing_sources(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    single_page_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "documentos unidos.pdf"
    original_first = sample_pdf.read_bytes()
    original_second = single_page_pdf.read_bytes()

    window._begin_merge(
        (sample_pdf, single_page_pdf),
        destination,
        allow_replace=False,
        insert_separator_pages=True,
    )
    wait_until_idle(qtbot, window)

    assert len(PdfReader(destination).pages) == 5
    assert sample_pdf.read_bytes() == original_first
    assert single_page_pdf.read_bytes() == original_second
    assert window._progress_dialog is None
    assert window.status_message.text() == f"PDF unido criado: {destination.name}"


def test_merge_success_shows_confirmation(
    qtbot,
    window: MainWindow,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "unido.pdf"
    confirmations: list[tuple[str, str]] = []
    window._show_pdf_operation_success = (  # type: ignore[method-assign]
        lambda title, message: confirmations.append((title, message))
    )
    window._merging = True

    window._on_merge_succeeded(destination)

    assert confirmations == [
        ("Junção concluída", f"PDF unido criado com sucesso.\n\nArquivo: {destination.name}")
    ]


def test_merge_cancel_keeps_feedback_visible_until_worker_finishes(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    started = Event()
    cancellation_seen = Event()
    release_cleanup = Event()

    def cancellable_merge(
        _sources: Sequence[Path],
        _destination: Path,
        *,
        allow_replace: bool,
        insert_separator_pages: bool,
        progress_callback: Callable[[int, int], None],
        is_cancelled: Callable[[], bool],
    ) -> Path:
        del allow_replace
        del insert_separator_pages
        progress_callback(0, 4)
        started.set()
        while not is_cancelled():
            time.sleep(0.005)
        cancellation_seen.set()
        release_cleanup.wait(timeout=2)
        raise PdfOperationError(PdfErrorCode.USER_CANCELLED, operation="merge")

    monkeypatch.setattr(window.export_service, "merge_pdfs", cancellable_merge)
    window._begin_merge(
        (tmp_path / "primeiro.pdf", tmp_path / "segundo.pdf"),
        tmp_path / "cancelado.pdf",
        allow_replace=False,
    )
    qtbot.waitUntil(started.is_set, timeout=2_000)
    dialog = window._progress_dialog
    assert dialog is not None
    progress_bar = dialog.findChild(QProgressBar)
    assert progress_bar is not None
    assert progress_bar.accessibleName() == "Progresso da operação com PDF"
    cancel_button = next(
        button for button in dialog.findChildren(QPushButton) if button.text() == "Cancelar"
    )

    try:
        qtbot.mouseClick(cancel_button, Qt.MouseButton.LeftButton)
        qtbot.waitUntil(cancellation_seen.is_set, timeout=2_000)
        assert dialog.isVisible()
        assert window._progress_cancelling
        assert dialog.windowTitle() == "Cancelando operação"
    finally:
        release_cleanup.set()

    wait_until_idle(qtbot, window)
    assert window._progress_dialog is None
    assert not window._merging
    assert window.merge_pdfs_action.isEnabled()
    assert not (tmp_path / "cancelado.pdf").exists()
    assert window.status_message.text() == "Junção cancelada; nenhum arquivo foi criado."


def test_split_dialog_uses_the_visible_edited_document(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination_directory = tmp_path / "separados"
    destination_directory.mkdir()
    original = sample_pdf.read_bytes()
    shown_errors: list[PdfOperationError] = []
    monkeypatch.setattr(
        ErrorPresenter,
        "show",
        staticmethod(lambda _parent, error: shown_errors.append(error)),
    )
    open_and_wait(qtbot, window, sample_pdf)
    window._on_pages_reordered([2, 0, 1], {2})
    wait_until_idle(qtbot, window)
    effective_source = window._active_preview_path
    assert effective_source is not None

    window._begin_split(
        effective_source,
        destination_directory,
        ((0, 1),),
        output_stem=sample_pdf.stem,
    )
    wait_until_idle(qtbot, window)

    outputs = tuple(destination_directory.glob("*.pdf"))
    assert not shown_errors
    assert len(outputs) == 1
    texts = [page.extract_text() or "" for page in PdfReader(outputs[0]).pages]
    assert "3" in texts[0]
    assert "1" in texts[1]
    assert sample_pdf.read_bytes() == original
    assert window.status_message.text() == "Separação concluída: 1 arquivo criado."

    window.session.is_dirty = False
    window.close()
    qtbot.waitUntil(lambda: not effective_source.exists(), timeout=2_000)


def test_split_worker_creates_outputs_without_an_active_session(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination_directory = tmp_path / "saidas"
    destination_directory.mkdir()

    window._begin_split(
        sample_pdf,
        destination_directory,
        ((0,), (1, 2)),
        output_stem=sample_pdf.stem,
    )
    wait_until_idle(qtbot, window)

    outputs = sorted(destination_directory.glob("*.pdf"))
    assert len(outputs) == 2
    assert [len(PdfReader(path).pages) for path in outputs] == [1, 2]
    assert window._progress_dialog is None


def test_split_worker_keeps_an_open_identity_document_usable(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination_directory = tmp_path / "identidade"
    destination_directory.mkdir()
    open_and_wait(qtbot, window, sample_pdf)

    window._begin_split(
        sample_pdf,
        destination_directory,
        ((0, 1),),
        output_stem=sample_pdf.stem,
    )
    wait_until_idle(qtbot, window)

    assert len(tuple(destination_directory.glob("*.pdf"))) == 1
    assert window.session.source_path == sample_pdf
    assert window.editor_view.pdf_view.document() is window._document


def test_split_dialog_passes_active_preview_and_logical_groups(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination_directory = tmp_path / "destino"
    destination_directory.mkdir()
    captured_dialog_arguments: dict[str, object] = {}
    captured_operation_arguments: dict[str, object] = {}

    class AcceptedSplitDialog:
        def __init__(self, _parent: object, **kwargs: object) -> None:
            captured_dialog_arguments.update(kwargs)
            self.directory = destination_directory
            self.groups = ((0, 2),)
            self.output_prefix = "cliente_"
            self.output_suffix = "_final"

        @staticmethod
        def exec() -> QDialog.DialogCode:
            return QDialog.DialogCode.Accepted

    def capture_begin_split(
        source: Path,
        directory: Path,
        groups: tuple[tuple[int, ...], ...],
        *,
        output_stem: str,
        output_prefix: str,
        output_suffix: str,
    ) -> None:
        captured_operation_arguments.update(
            source=source,
            directory=directory,
            groups=groups,
            output_stem=output_stem,
            output_prefix=output_prefix,
            output_suffix=output_suffix,
        )

    monkeypatch.setattr(main_window_module, "SplitPdfDialog", AcceptedSplitDialog)
    monkeypatch.setattr(window, "_begin_split", capture_begin_split)
    open_and_wait(qtbot, window, sample_pdf)
    window._on_pages_reordered([2, 0, 1], {2})
    wait_until_idle(qtbot, window)
    effective_source = window._active_preview_path
    assert effective_source is not None

    window.show_split_dialog()

    assert captured_dialog_arguments["page_count"] == 3
    assert captured_dialog_arguments["selected_pages"] == {0}
    assert captured_dialog_arguments["source_name"] == sample_pdf.name
    assert captured_operation_arguments == {
        "source": effective_source,
        "directory": destination_directory,
        "groups": ((0, 2),),
        "output_stem": sample_pdf.stem,
        "output_prefix": "cliente_",
        "output_suffix": "_final",
    }

    window.session.is_dirty = False
    window.close()
    qtbot.waitUntil(lambda: not effective_source.exists(), timeout=2_000)
