from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader
from PySide6.QtCore import QMimeData, QPoint, QSizeF, Qt, QUrl
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QDialog, QLabel, QMessageBox, QWidget

from hefe_pdf.config import APP_NAME
from hefe_pdf.models.visual_element import FreehandElement, ShapeElement, TextBoxElement
from hefe_pdf.services.errors import PdfErrorCode, PdfOperationError
from hefe_pdf.services.pdf_print_service import PrintResult
from hefe_pdf.ui import main_window as main_window_module
from hefe_pdf.ui.dialogs.text_box_dialog import TextBoxPlacementPreview
from hefe_pdf.ui.editor_view import TextBoxEditorOverlay
from hefe_pdf.ui.error_presenter import ErrorPresenter
from hefe_pdf.ui.main_window import MainWindow
from hefe_pdf.utils.paths import new_preview_path


class _PageDocument:
    def pagePointSize(self, _page: int) -> QSizeF:  # noqa: N802
        return QSizeF(600, 800)

    def close(self) -> None:
        pass

    def deleteLater(self) -> None:  # noqa: N802
        pass


class _ConfiguredPrinter:
    def setCreator(self, _creator: str) -> None:  # noqa: N802
        pass

    def setDocName(self, _name: str) -> None:  # noqa: N802
        pass


class _AcceptedPrintPreviewDialog:
    def __init__(self, _snapshot: Path, _service: object, **kwargs: object) -> None:
        page_count = int(kwargs["page_count"])
        self.printer = _ConfiguredPrinter()
        self.page_indexes = tuple(range(page_count))

    def exec(self) -> QDialog.DialogCode:
        return QDialog.DialogCode.Accepted


class _RecordingPrintService:
    def __init__(self) -> None:
        self.page_indexes: tuple[int, ...] = ()

    def create_session_snapshot(
        self,
        source: Path,
        *_args: object,
        **_kwargs: object,
    ) -> Path:
        snapshot = new_preview_path()
        snapshot.write_bytes(source.read_bytes())
        return snapshot

    def print_pdf_to_printer(
        self,
        *_args,
        **kwargs,
    ) -> PrintResult:  # type: ignore[no-untyped-def]
        self.page_indexes = tuple(kwargs["page_indexes"])
        return PrintResult(pages_printed=len(self.page_indexes))


@pytest.fixture
def window(qtbot) -> MainWindow:  # type: ignore[no-untyped-def]
    widget = MainWindow()
    qtbot.addWidget(widget)
    widget.show()
    qtbot.wait(50)
    return widget


def wait_until_idle(qtbot, window: MainWindow, *, timeout: int = 10_000) -> None:  # type: ignore[no-untyped-def]
    qtbot.waitUntil(
        lambda: not window._is_busy and not window._workers,
        timeout=timeout,
    )


def open_and_wait(qtbot, window: MainWindow, path: Path) -> None:  # type: ignore[no-untyped-def]
    window.open_pdf(path)
    qtbot.waitUntil(lambda: window.session.is_active and not window._opening, timeout=10_000)
    wait_until_idle(qtbot, window)


def test_initial_state_exposes_available_actions(window: MainWindow) -> None:
    assert window.windowTitle() == APP_NAME
    assert window.content_stack.currentWidget() is window.home_view
    assert window.open_action.isEnabled()
    assert not window.save_action.isEnabled()
    assert not window.close_document_action.isEnabled()
    assert not window.print_action.isEnabled()
    assert not window.previous_page_action.isEnabled()
    assert not window.rotate_left_action.isEnabled()
    assert not window.extract_pages_action.isEnabled()
    assert not window.add_text_box_action.isEnabled()
    assert window.page_status.text() == "Nenhum documento aberto"
    assert window.home_view.open_button.text() == "Abrir PDF"
    assert not window.home_view.organize_button.isVisible()
    assert not window.home_view.merge_button.isVisible()
    assert not window.home_view.split_button.isVisible()
    assert window.home_view.images_to_pdf_button.text() == "Imagens -> PDF"
    assert window.home_view.images_to_pdf_button.isEnabled()
    assert window.home_view.pdf_to_images_button.text() == "PDF -> Imagens"
    assert window.home_view.pdf_to_images_button.isEnabled()


def test_home_ribbon_places_printing_after_documents(window: MainWindow) -> None:
    home_page = window.ribbon_tabs.widget(0)
    captions = [
        label.text()
        for label in home_page.findChildren(QLabel)
        if label.objectName() == "ribbonGroupCaption"
    ]

    assert captions == ["Arquivo", "Histórico", "Documentos", "Impressão"]
    assert window.print_action.text() == "Imprimir"
    assert QKeySequence(QKeySequence.StandardKey.Print) in window.print_action.shortcuts()


def test_print_action_sends_all_pages_to_background_service(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    service = _RecordingPrintService()
    monkeypatch.setattr(
        main_window_module,
        "PrintPreviewDialog",
        _AcceptedPrintPreviewDialog,
    )
    window = MainWindow(print_service=service)  # type: ignore[arg-type]
    qtbot.addWidget(window)
    source = tmp_path / "documento.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)

    window.print_action.trigger()
    qtbot.waitUntil(lambda: not window._printing and not window._workers, timeout=2_000)

    assert service.page_indexes == (0, 1, 2)
    assert window.status_message.text() == "3 páginas enviadas para impressão."


def test_edit_ribbon_groups_geometric_annotations_in_forms_menu(
    window: MainWindow,
) -> None:
    forms_button = window._forms_button
    assert forms_button is not None
    assert forms_button.text() == "Formas"
    assert window.fill_shape_action.text() == "Preencher\nforma"

    menu = forms_button.menu()
    assert menu is not None
    action_names = [action.text() for action in menu.actions() if not action.isSeparator()]

    assert action_names == [
        "Desenho livre",
        "Retângulo",
        "Elipse",
        "Triângulo",
        "Losango",
        "Linha",
        "Seta",
        "Destaque",
    ]
    text_colors = [
        window.text_box_color_combo.itemData(index)
        for index in range(window.text_box_color_combo.count())
    ]
    annotation_colors = [
        window.annotation_color_combo.itemData(index)
        for index in range(window.annotation_color_combo.count())
    ]
    assert text_colors == annotation_colors


def test_text_box_ribbon_controls_create_and_update_visual_text(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    monkeypatch.setattr(window, "_apply_session_edit", lambda mutation, **_kwargs: mutation())

    window.text_box_font_spin.setValue(15)
    window.text_box_alignment_combo.setCurrentIndex(
        window.text_box_alignment_combo.findData("center")
    )
    window.add_text_box()

    assert len(window.session.text_boxes) == 1
    text_box = window.session.text_boxes[0]
    assert text_box.text == "Texto"
    assert text_box.source_page == 0
    assert text_box.alignment == "center"
    assert text_box.color == "#FFFFFF"

    window.update_active_text_box_text("Texto visual HEFE")
    assert window.session.text_boxes[0].text == "Texto visual HEFE"
    assert window.undo_action.isEnabled()

    window.text_box_color_combo.setCurrentIndex(window.text_box_color_combo.findData("#1B2430"))
    window.update_active_text_box()
    assert window.session.text_boxes[0].color == "#1B2430"

    window.text_box_position_combo.setCurrentIndex(0)
    window.update_active_text_box()

    assert window.session.text_boxes[0].y == 0.12
    window.move_active_text_box(0.33, 0.24, 0.5, 0.12)

    assert window.session.text_boxes[0].x == 0.33
    assert window.session.text_boxes[0].y == 0.24
    window.session.is_dirty = False


def test_text_box_uses_selected_page_when_one_page_is_selected(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    window.editor_view.thumbnails.set_selected_pages({1}, current_page=1)
    window._on_thumbnail_selection_changed({1})
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window.add_text_box()

    assert len(window.session.text_boxes) == 1
    assert window.session.text_boxes[0].source_page == 1
    assert window.session.text_boxes[0].text == "Texto"
    window.session.is_dirty = False


def test_text_box_follows_current_page_when_single_selection_is_synced(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    window.go_to_page(1)
    qtbot.waitUntil(lambda: window.editor_view.pdf_view.pageNavigator().currentPage() == 1)
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window.add_text_box()

    assert len(window.session.text_boxes) == 1
    assert window.session.text_boxes[0].source_page == 1
    assert window.session.selected_pages == {1}
    window.session.is_dirty = False


def test_text_box_action_is_visible_after_clicking_second_thumbnail(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)
    thumbnail = window.editor_view.thumbnails
    second_page = thumbnail.item(1)
    assert second_page is not None

    qtbot.mouseClick(
        thumbnail.viewport(),
        Qt.MouseButton.LeftButton,
        pos=thumbnail.visualItemRect(second_page).center(),
    )
    qtbot.waitUntil(
        lambda: window.editor_view.pdf_view.pageNavigator().currentPage() == 1,
    )

    window.add_text_box_action.trigger()

    qtbot.waitUntil(lambda: len(window.session.text_boxes) == 1)
    text_box = window.session.text_boxes[0]
    overlay = window.editor_view.text_box_overlay
    box_rect = overlay._box_rect()
    assert text_box.source_page == 1
    assert overlay._editor.isVisible()
    assert box_rect.bottom() > 0
    assert box_rect.top() < overlay.height()
    window.session.is_dirty = False


def test_text_box_uses_current_thumbnail_when_selection_is_stale(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    window._rebuild_thumbnails(current_page=0)
    window.editor_view.thumbnails.set_selected_pages({0}, current_page=1)
    window.session.select_pages({0})
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window.add_text_box()

    assert len(window.session.text_boxes) == 1
    assert window.session.text_boxes[0].source_page == 1
    assert window.session.selected_pages == {1}
    assert window.editor_view.thumbnails.selected_page_indices() == [1]
    window.session.is_dirty = False


@pytest.mark.parametrize("kind", ["image", "signature"])
def test_visual_image_uses_selected_page_when_one_page_is_selected(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    window.editor_view.thumbnails.set_selected_pages({1}, current_page=1)
    window._on_thumbnail_selection_changed({1})
    window._document = _PageDocument()  # type: ignore[assignment]
    image = tmp_path / "imagem.png"
    Image.new("RGB", (120, 60), (30, 90, 160)).save(image)
    monkeypatch.setattr(
        main_window_module.QFileDialog,
        "getOpenFileName",
        lambda *_args, **_kwargs: (str(image), ""),
    )
    monkeypatch.setattr(
        window.conversion_service,
        "inspect_editor_image",
        lambda _path: (120, 60),
    )
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window._add_visual_image(kind=kind)

    assert len(window.session.images) == 1
    assert window.session.images[0].source_page == 1
    assert window.session.images[0].kind == kind
    window.session.is_dirty = False


def test_freehand_uses_selected_page_when_one_page_is_selected(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 3)
    window._set_document_active(True)
    window.editor_view.thumbnails.set_selected_pages({1}, current_page=1)
    window._on_thumbnail_selection_changed({1})
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())

    window.add_freehand_element(((0.1, 0.1), (0.2, 0.2), (0.3, 0.1)))

    assert len(window.session.freehand) == 1
    assert window.session.freehand[0].source_page == 1
    window.session.is_dirty = False


def test_text_box_preview_paints_page_pixmap(qtbot) -> None:  # type: ignore[no-untyped-def]
    preview = TextBoxPlacementPreview()
    qtbot.addWidget(preview)
    preview.resize(420, 320)
    page = QPixmap(240, 320)
    page.fill()
    preview.set_pixmap(page)

    target = QPixmap(preview.size())
    preview.render(target)

    assert not target.isNull()


def test_question_buttons_are_localized(qtbot) -> None:  # type: ignore[no-untyped-def]
    box = QMessageBox()
    qtbot.addWidget(box)
    box.setStandardButtons(
        QMessageBox.StandardButton.Discard
        | QMessageBox.StandardButton.Cancel
        | QMessageBox.StandardButton.Yes
        | QMessageBox.StandardButton.No
    )

    MainWindow._localize_question_buttons(box)

    assert box.button(QMessageBox.StandardButton.Discard).text() == "Sim"
    assert box.button(QMessageBox.StandardButton.Cancel).text() == "Cancelar"
    assert box.button(QMessageBox.StandardButton.Yes).text() == "Sim"
    assert box.button(QMessageBox.StandardButton.No).text() == "Não"


def test_text_box_overlay_exposes_inline_editor(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="Texto",
        x=0.2,
        y=0.2,
        width=0.8,
        height=0.3,
        font_size=16,
    )
    edited = QSignalSpy(overlay.textEdited)

    overlay.show_box(QSizeF(595, 842), element)
    qtbot.waitUntil(lambda: overlay._editor.hasFocus(), timeout=1_000)
    overlay._editor.setPlainText("Texto direto na caixa")
    overlay._editor.editingFinished.emit(overlay._editor.toPlainText().strip())
    fitted_box = overlay.current_box()
    target = QPixmap(overlay.size())
    overlay.render(target)

    assert overlay.isVisible()
    assert overlay._editor.isVisible()
    assert overlay._editor.hasFocus()
    assert fitted_box is not None
    assert fitted_box[2] < 0.8
    assert fitted_box[3] < 0.3
    assert edited.count() == 1
    assert edited.at(0)[0] == "Texto direto na caixa"
    assert not target.isNull()


def test_text_box_overlay_paints_inactive_text_boxes(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    inactive = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="Primeira caixa",
        x=0.1,
        y=0.2,
        width=0.28,
        height=0.08,
        font_size=18,
        color="#FFFFFF",
    )
    active = TextBoxElement(
        element_id="txt-2",
        source_page=0,
        text="Segunda caixa",
        x=0.52,
        y=0.2,
        width=0.28,
        height=0.08,
        font_size=18,
        color="#FFFFFF",
    )

    overlay.show_elements(QSizeF(595, 842), (inactive, active), active.element_id)
    target = QPixmap(overlay.size())
    target.fill(QColor("#123456"))
    overlay.render(target)

    center = overlay._element_rect(inactive).center().toPoint()
    rendered = target.toImage().pixelColor(center)
    assert rendered == QColor("#123456")
    assert not target.isNull()


def test_text_box_overlay_preserves_size_when_font_size_changes(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="Texto grande",
        x=0.2,
        y=0.2,
        width=0.26,
        height=0.05,
        font_size=34,
        color="#FFFFFF",
    )

    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)
    fitted_box = overlay.current_box()

    assert fitted_box is not None
    assert fitted_box[2] == pytest.approx(element.width)
    assert fitted_box[3] == pytest.approx(element.height)


def test_text_box_overlay_preserves_saved_manual_size_for_long_text(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="tetetetetetetetetetetete",
        x=0.2,
        y=0.2,
        width=0.12,
        height=0.06,
        font_size=16,
        color="#EB5757",
    )

    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)

    assert overlay.current_box() == pytest.approx((0.2, 0.2, 0.12, 0.06))
    assert overlay._editor.isVisible()


def test_text_box_overlay_grows_down_when_width_is_compressed(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="TesteHEFEPDFTesteHEFEPDF",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.06,
        font_size=18,
        color="#EB5757",
    )
    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)
    start_rect = overlay._box_rect()
    start_handle = overlay._resize_handle_rects(start_rect)["top-right"].center().toPoint()

    qtbot.mousePress(overlay, Qt.MouseButton.LeftButton, pos=start_handle)
    qtbot.mouseMove(overlay, pos=start_handle - QPoint(110, 0))

    compressed_box = overlay.current_box()
    assert compressed_box is not None
    assert compressed_box[2] < element.width
    assert compressed_box[3] > element.height
    assert compressed_box[1] == pytest.approx(element.y)

    qtbot.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=start_handle - QPoint(110, 0))


def test_freehand_mode_shows_overlay_without_existing_elements(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())

    overlay.show_elements(QSizeF(595, 842), (), None)
    assert not overlay.isVisible()

    overlay.set_freehand_mode(True)

    assert overlay.isVisible()


def test_freehand_preview_style_updates_before_mouse_release(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    overlay.show_elements(QSizeF(595, 842), (), None)
    overlay.set_freehand_mode(True)
    overlay._freehand_points = [(0.1, 0.1), (0.2, 0.2)]

    overlay.set_freehand_style(color="#EB5757", stroke_width=3.5)

    assert overlay._freehand_color == "#EB5757"
    assert overlay._freehand_stroke_width == 3.5


def test_freehand_overlay_routes_undo_redo_shortcuts(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    undo_spy = QSignalSpy(overlay.undoRequested)
    redo_spy = QSignalSpy(overlay.redoRequested)

    overlay.show_elements(QSizeF(595, 842), (), None)
    overlay.set_freehand_mode(True)
    qtbot.keyClick(overlay, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(
        overlay,
        Qt.Key.Key_Z,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )

    assert undo_spy.count() == 1
    assert redo_spy.count() == 1


def test_clicking_existing_freehand_does_not_start_rect_drag(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = FreehandElement(
        element_id="free-1",
        source_page=0,
        points=((0.2, 0.2), (0.24, 0.24), (0.28, 0.2)),
    )
    selected = QSignalSpy(overlay.elementSelected)

    overlay.show_elements(QSizeF(595, 842), (element,), None)
    qtbot.mouseClick(
        overlay,
        Qt.MouseButton.LeftButton,
        pos=overlay._element_rect(element).center().toPoint(),
    )

    assert selected.count() == 1
    assert overlay._box is None


def test_clicking_empty_overlay_deselects_shape_until_clicked_again(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = ShapeElement(
        element_id="shape-1",
        source_page=0,
        kind="rectangle",
        x=0.25,
        y=0.25,
        width=0.2,
        height=0.14,
    )
    selected = QSignalSpy(overlay.elementSelected)
    deselected = QSignalSpy(overlay.elementDeselected)

    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)
    assert overlay._active_id == element.element_id

    qtbot.mouseClick(
        overlay,
        Qt.MouseButton.LeftButton,
        pos=overlay._page_rect().topLeft().toPoint() + QPoint(10, 10),
    )

    assert deselected.count() == 1
    assert overlay._active_id is None
    assert overlay._box is None

    qtbot.mouseClick(
        overlay,
        Qt.MouseButton.LeftButton,
        pos=overlay._element_rect(element).center().toPoint(),
    )

    assert selected.count() == 1
    assert overlay._active_id == element.element_id


def test_custom_annotation_color_updates_freehand_style(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        main_window_module.QColorDialog,
        "getColor",
        staticmethod(lambda *_args, **_kwargs: QColor("#123456")),
    )
    custom_index = window.annotation_color_combo.findData("__custom__")

    window.annotation_color_combo.setCurrentIndex(custom_index)
    window.choose_custom_annotation_color(custom_index)

    assert window._custom_annotation_color == "#123456"
    assert window.editor_view.text_box_overlay._freehand_color == "#123456"
    assert window.annotation_color_combo.itemText(custom_index) == "Personalizada #123456"


def test_custom_text_box_color_updates_selected_text_box(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 1)
    window._set_document_active(True)
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())
    selected_colors: list[str] = []

    def choose_color(*_args, **_kwargs) -> QColor:  # type: ignore[no-untyped-def]
        selected_colors.append("#123456")
        return QColor("#123456")

    monkeypatch.setattr(
        main_window_module.QColorDialog,
        "getColor",
        staticmethod(choose_color),
    )
    window.add_text_box()
    custom_index = window.text_box_color_combo.findData("__custom__")

    window.text_box_color_combo.setCurrentIndex(custom_index)

    assert selected_colors == ["#123456"]
    assert window.session.text_boxes[0].color == "#123456"
    assert window.text_box_color_combo.itemText(custom_index) == "Personalizada #123456"
    window.session.is_dirty = False


def test_custom_text_box_color_can_be_selected_before_creating_box(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 1)
    window._set_document_active(True)
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())
    monkeypatch.setattr(
        main_window_module.QColorDialog,
        "getColor",
        staticmethod(lambda *_args, **_kwargs: QColor("#654321")),
    )
    custom_index = window.text_box_color_combo.findData("__custom__")

    window.text_box_color_combo.setCurrentIndex(custom_index)
    window.add_text_box()

    assert window.session.text_boxes[0].color == "#654321"
    assert window.text_box_color_combo.itemText(custom_index) == "Personalizada #654321"
    window.session.is_dirty = False


def test_save_success_shows_confirmation(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    destination = tmp_path / "salvo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 1)
    confirmations: list[tuple[str, str]] = []
    window._show_pdf_operation_success = (  # type: ignore[method-assign]
        lambda title, message: confirmations.append((title, message))
    )

    window._on_save_succeeded(destination)

    assert confirmations == [
        ("PDF salvo", f"PDF salvo com sucesso.\n\nArquivo: {destination.name}")
    ]
    assert window.session.save_destination == destination
    assert not window.session.is_dirty


def test_fill_shape_button_icon_uses_selected_annotation_color(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    icon_requests: list[tuple[str, str | None]] = []

    def fake_action_icon(name: str, *, color: str | None = None) -> QIcon:
        icon_requests.append((name, color))
        return QIcon()

    monkeypatch.setattr(main_window_module, "action_icon", fake_action_icon)

    window.annotation_color_combo.setCurrentIndex(window.annotation_color_combo.findData("#27AE60"))
    window.update_annotation_style()

    assert ("shape-fill", "#27AE60") in icon_requests


def test_inline_text_editor_routes_undo_redo_shortcuts_to_app(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    qtbot.waitExposed(parent)
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="Texto",
        x=0.2,
        y=0.2,
        width=0.26,
        height=0.08,
        font_size=18,
        color="#FFFFFF",
    )
    undo_spy = QSignalSpy(overlay.undoRequested)
    redo_spy = QSignalSpy(overlay.redoRequested)

    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)
    qtbot.waitUntil(lambda: overlay._editor.hasFocus(), timeout=1_000)
    qtbot.keyClick(overlay._editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(
        overlay._editor,
        Qt.Key.Key_Z,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )

    assert undo_spy.count() == 1
    assert redo_spy.count() == 1


def test_annotation_stroke_width_updates_freehand_style(window: MainWindow) -> None:
    window.annotation_stroke_spin.setValue(12)
    window.update_annotation_style()

    assert window.editor_view.text_box_overlay._freehand_stroke_width == 12


def test_visual_undo_uses_lightweight_path(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    source = tmp_path / "ativo.pdf"
    source.write_bytes(b"%PDF-1.4\n")
    window.session.open_document(source, 1)
    window.session.add_freehand_element(
        logical_page=0,
        points=((0.1, 0.1), (0.2, 0.2)),
    )
    used_lightweight_path = False

    def apply_lightweight(mutation, **_kwargs):  # type: ignore[no-untyped-def]
        nonlocal used_lightweight_path
        used_lightweight_path = True
        return mutation()

    monkeypatch.setattr(window, "_apply_text_box_edit", apply_lightweight)
    monkeypatch.setattr(
        window,
        "_apply_session_edit",
        lambda *_args, **_kwargs: pytest.fail("undo visual nao deve recarregar preview"),
    )

    window.undo()

    assert used_lightweight_path
    assert not window.session.freehand


def test_required_shortcuts_are_registered(window: MainWindow) -> None:
    def shortcut_texts(action) -> set[str]:  # type: ignore[no-untyped-def]
        return {shortcut.toString() for shortcut in action.shortcuts()}

    assert "Ctrl+O" in shortcut_texts(window.open_action)
    assert "Ctrl+S" in shortcut_texts(window.save_action)
    assert "Ctrl+Shift+S" in shortcut_texts(window.save_as_action)
    assert "Ctrl+W" in shortcut_texts(window.close_document_action)
    assert "Ctrl+Z" in shortcut_texts(window.undo_action)
    assert "Ctrl+Y" in shortcut_texts(window.redo_action)
    assert "Ctrl+Shift+Z" in shortcut_texts(window.redo_action)
    assert window.undo_action.shortcutContext() == Qt.ShortcutContext.ApplicationShortcut
    assert window.redo_action.shortcutContext() == Qt.ShortcutContext.ApplicationShortcut
    assert QKeySequence("Ctrl+=").toString() in shortcut_texts(window.zoom_in_action)
    assert QKeySequence("Ctrl+-").toString() in shortcut_texts(window.zoom_out_action)


def test_open_valid_pdf_updates_viewer_and_generates_thumbnail(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    thumbnail_spy = QSignalSpy(window.thumbnail_service.thumbnail_ready)

    open_and_wait(qtbot, window, sample_pdf)

    assert window.session.source_path == sample_pdf
    assert window.session.page_count == 3
    assert window._document.status() == QPdfDocument.Status.Ready
    assert window.editor_view.pdf_view.document() is window._document
    assert window.editor_view.thumbnails.count() == 3
    assert window.content_stack.currentWidget() is window.editor_view
    assert window.page_selector.maximum() == 3
    assert window.page_status.text() == "Página 1 de 3"
    assert window.windowTitle() == f"{sample_pdf.name} - {APP_NAME}"
    assert window.editor_view.thumbnails.hasFocus()

    window.thumbnail_service.request_page(0)
    qtbot.waitUntil(lambda: thumbnail_spy.count() > 0, timeout=10_000)
    assert thumbnail_spy.at(0)[0] == 0
    assert not thumbnail_spy.at(0)[1].isNull()


def test_navigation_zoom_and_page_modes(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)

    window.go_to_page(2)
    qtbot.waitUntil(
        lambda: window.editor_view.pdf_view.pageNavigator().currentPage() == 2,
        timeout=5_000,
    )
    assert window.page_selector.value() == 3
    assert window.editor_view.thumbnails.currentRow() == 2
    assert window.page_status.text() == "Página 3 de 3"

    window.set_zoom_factor(1.5)
    assert window.editor_view.pdf_view.zoomMode() == QPdfView.ZoomMode.Custom
    assert window.editor_view.pdf_view.zoomFactor() == pytest.approx(1.5)

    window.fit_to_page()
    assert window.editor_view.pdf_view.zoomMode() == QPdfView.ZoomMode.FitInView
    window.fit_to_width()
    assert window.editor_view.pdf_view.zoomMode() == QPdfView.ZoomMode.FitToWidth

    window.set_continuous_mode(False)
    assert window.editor_view.pdf_view.pageMode() == QPdfView.PageMode.SinglePage
    window.set_continuous_mode(True)
    assert window.editor_view.pdf_view.pageMode() == QPdfView.PageMode.MultiPage


def test_failed_open_preserves_current_document(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
    window: MainWindow,
    sample_pdf: Path,
    corrupt_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    shown_errors: list[PdfOperationError] = []
    monkeypatch.setattr(
        ErrorPresenter,
        "show",
        staticmethod(lambda _parent, error: shown_errors.append(error)),
    )
    open_and_wait(qtbot, window, sample_pdf)
    active_document = window._document

    window.open_pdf(corrupt_pdf)
    wait_until_idle(qtbot, window)

    assert window.session.source_path == sample_pdf
    assert window._document is active_document
    assert shown_errors
    assert shown_errors[-1].code == PdfErrorCode.INVALID_PDF
    assert window.status_message.text() == "Não foi possível abrir o documento."


def test_save_worker_creates_validated_copy(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "cópia da interface.pdf"
    original = sample_pdf.read_bytes()
    open_and_wait(qtbot, window, sample_pdf)

    window._begin_save(destination, allow_replace=False)
    wait_until_idle(qtbot, window)

    assert destination.exists()
    assert destination.read_bytes() == original
    assert window.session.save_destination == destination
    assert not window.session.is_dirty
    assert sample_pdf.read_bytes() == original
    assert window.status_message.text() == f"Cópia salva: {destination.name}"


def test_save_flushes_active_inline_text_box(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    destination = tmp_path / "com-caixa-de-texto.pdf"
    open_and_wait(qtbot, window, sample_pdf)

    window.add_text_box()
    qtbot.waitUntil(lambda: window.editor_view.text_box_overlay._editor.hasFocus())
    window.editor_view.text_box_overlay._editor.setPlainText("Texto salvo direto da caixa")
    window.editor_view.text_box_overlay._box.setWidth(0.26)
    window.editor_view.text_box_overlay._box.setHeight(0.08)

    window._begin_save(destination, allow_replace=False)
    wait_until_idle(qtbot, window)

    saved_text = (PdfReader(destination).pages[0].extract_text() or "").replace("\n", " ")
    assert "Texto salvo direto da caixa" in saved_text
    assert not window.session.is_dirty


def test_close_document_releases_session_and_returns_home(
    qtbot,
    window: MainWindow,
    sample_pdf: Path,
) -> None:  # type: ignore[no-untyped-def]
    open_and_wait(qtbot, window, sample_pdf)

    window.close_document()
    qtbot.waitUntil(lambda: not window.session.is_active)

    assert window.content_stack.currentWidget() is window.home_view
    assert window.editor_view.thumbnails.count() == 0
    assert window.windowTitle() == APP_NAME
    assert window.page_status.text() == "Nenhum documento aberto"
    assert window.home_view.open_button.hasFocus()


def test_pages_ribbon_hides_only_help_on_narrow_window(
    qtbot,
    window: MainWindow,
) -> None:  # type: ignore[no-untyped-def]
    window.ribbon_tabs.setCurrentIndex(1)
    assert not hasattr(window, "_pages_selection_more_options_button")
    window.resize(980, 680)
    qtbot.wait(20)
    assert not window._pages_hint.isVisible()
    assert window.rotate_left_action.text() == "Esquerda"

    window.resize(1280, 820)
    qtbot.waitUntil(window._pages_hint.isVisible)


def test_edit_ribbon_keeps_element_group_labeled_and_compact_menu(
    qtbot,
    window: MainWindow,
) -> None:  # type: ignore[no-untyped-def]
    window.ribbon_tabs.setCurrentIndex(2)
    assert len(window._element_ribbon_buttons) == 2
    assert window._element_more_options_button is not None
    assert window._element_more_options_button.menu() is not None
    menu_texts = [
        action.text()
        for action in window._element_more_options_button.menu().actions()
        if action.text()
    ]
    assert "Na frente" in menu_texts
    assert "Duplicar" in menu_texts
    assert "Excluir elemento" in menu_texts
    assert "Refazer" in menu_texts

    window.resize(980, 680)
    assert all(
        button.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        for button in window._element_ribbon_buttons
    )
    assert (
        window._element_more_options_button.toolButtonStyle()
        == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
    )

    window.resize(1600, 900)
    assert all(
        button.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
        for button in window._element_ribbon_buttons
    )
    assert (
        window._element_more_options_button.toolButtonStyle()
        == Qt.ToolButtonStyle.ToolButtonTextUnderIcon
    )


def test_home_uses_compact_hero_on_narrow_window(
    qtbot,
    window: MainWindow,
) -> None:  # type: ignore[no-untyped-def]
    window.resize(900, 500)
    qtbot.waitUntil(lambda: not window.home_view.quick_start_panel.isVisible())
    assert window.home_view.open_button.isVisible()
    assert not window.home_view.organize_button.isVisible()
    assert not window.home_view.merge_button.isVisible()
    assert not window.home_view.split_button.isVisible()
    assert window.home_view.images_to_pdf_button.isVisible()
    assert window.home_view.pdf_to_images_button.isVisible()

    window.resize(1280, 820)
    qtbot.waitUntil(window.home_view.quick_start_panel.isVisible)


def test_drag_and_drop_filter_accepts_one_local_pdf(
    sample_pdf: Path,
    tmp_path: Path,
) -> None:
    text_file = tmp_path / "notas.txt"
    text_file.write_text("texto", encoding="utf-8")
    mime_data = QMimeData()
    mime_data.setUrls(
        [
            QUrl.fromLocalFile(str(sample_pdf)),
            QUrl.fromLocalFile(str(text_file)),
            QUrl("https://example.invalid/documento.pdf"),
        ]
    )

    assert MainWindow.pdf_paths_from_mime(mime_data) == [sample_pdf]
