from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QWidget

from hefe_pdf.models.visual_element import FreehandElement, ShapeElement, TextBoxElement
from hefe_pdf.ui.editor_view import TextBoxEditorOverlay
from hefe_pdf.ui.main_window import MainWindow


def test_selected_annotation_style_is_editable_from_ribbon(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    window.session.add_shape_element(
        logical_page=0,
        kind="rectangle",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.2,
        color="#2F80ED",
        stroke_width=2,
    )
    window._active_text_box_id = window.session.shapes[0].element_id
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())
    window._update_text_box_controls()

    window.annotation_color_combo.setCurrentIndex(window.annotation_color_combo.findData("#EB5757"))
    window.annotation_stroke_spin.setValue(9)
    window.fill_shape_action.setChecked(True)
    window.update_annotation_style()

    assert window.session.shapes[0].color == "#EB5757"
    assert window.session.shapes[0].stroke_width == 9
    assert window.session.shapes[0].filled
    assert window.session.undo_stack
    window.session.is_dirty = False


def test_selected_custom_freehand_style_is_reflected_in_controls(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    window.session.add_freehand_element(
        logical_page=0,
        points=((0.1, 0.1), (0.2, 0.25)),
        color="#123456",
        stroke_width=7,
    )
    window._active_text_box_id = window.session.freehand[0].element_id

    window._update_text_box_controls()

    assert window.annotation_color_combo.currentData() == "__custom__"
    assert "#123456" in window.annotation_color_combo.currentText()
    assert window.annotation_stroke_spin.value() == 7
    window.session.is_dirty = False


def test_highlight_preview_uses_selected_color(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    highlight = ShapeElement(
        element_id="highlight-1",
        source_page=0,
        kind="highlight",
        x=0.2,
        y=0.2,
        width=0.35,
        height=0.12,
        color="#EB5757",
        stroke_width=4,
    )
    overlay.show_elements(QSizeF(600, 800), (highlight,), None)
    target = QPixmap(overlay.size())
    target.fill(QColor("#FFFFFF"))

    overlay.render(target)

    center = overlay._element_rect(highlight).center().toPoint()
    rendered = target.toImage().pixelColor(center)
    assert rendered.red() > rendered.green() + 30
    assert abs(rendered.green() - rendered.blue()) < 10


def test_filled_shape_preview_paints_shape_body(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    shape = ShapeElement(
        element_id="shape-1",
        source_page=0,
        kind="ellipse",
        x=0.2,
        y=0.2,
        width=0.35,
        height=0.18,
        color="#EB5757",
        stroke_width=4,
        filled=True,
    )
    overlay.show_elements(QSizeF(600, 800), (shape,), None)
    target = QPixmap(overlay.size())
    target.fill(QColor("#FFFFFF"))

    overlay.render(target)

    center = overlay._element_rect(shape).center().toPoint()
    rendered = target.toImage().pixelColor(center)
    expected = QColor("#EB5757")
    assert abs(rendered.red() - expected.red()) <= 2
    assert abs(rendered.green() - expected.green()) <= 2
    assert abs(rendered.blue() - expected.blue()) <= 2


def test_active_shape_can_be_moved_with_mouse(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    shape = ShapeElement(
        element_id="shape-1",
        source_page=0,
        kind="rectangle",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.2,
    )
    overlay.show_elements(QSizeF(600, 800), (shape,), shape.element_id)
    start_rect = overlay._box_rect()

    qtbot.mousePress(overlay, Qt.MouseButton.LeftButton, pos=start_rect.center().toPoint())
    qtbot.mouseMove(overlay, pos=start_rect.center().toPoint() + QPoint(60, 40))
    qtbot.mouseRelease(
        overlay,
        Qt.MouseButton.LeftButton,
        pos=start_rect.center().toPoint() + QPoint(60, 40),
    )

    moved_box = overlay.current_box()
    assert moved_box is not None
    assert moved_box[0] > shape.x
    assert moved_box[1] > shape.y
    assert moved_box[2] == pytest.approx(shape.width)
    assert moved_box[3] == pytest.approx(shape.height)


def test_active_shape_can_be_resized_from_corner(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    shape = ShapeElement(
        element_id="shape-1",
        source_page=0,
        kind="triangle",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.2,
    )
    overlay.show_elements(QSizeF(600, 800), (shape,), shape.element_id)
    start_handle = overlay._resize_handle_rects(overlay._box_rect())["top-left"].center().toPoint()

    qtbot.mousePress(overlay, Qt.MouseButton.LeftButton, pos=start_handle)
    qtbot.mouseMove(overlay, pos=start_handle - QPoint(45, 35))
    qtbot.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=start_handle - QPoint(45, 35))

    resized_box = overlay.current_box()
    assert resized_box is not None
    assert resized_box[0] < shape.x
    assert resized_box[1] < shape.y
    assert resized_box[2] > shape.width
    assert resized_box[3] > shape.height


def test_active_shape_preview_uses_current_edit_box(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    shape = ShapeElement(
        element_id="shape-1",
        source_page=0,
        kind="rectangle",
        x=0.15,
        y=0.15,
        width=0.18,
        height=0.12,
        color="#EB5757",
        stroke_width=2,
        filled=True,
    )
    overlay.show_elements(QSizeF(600, 800), (shape,), shape.element_id)
    old_center = overlay._element_rect(shape).center().toPoint()
    overlay._box = QRectF(0.55, 0.55, shape.width, shape.height)
    new_center = overlay._box_rect().center().toPoint()
    target = QPixmap(overlay.size())
    target.fill(QColor("#FFFFFF"))

    overlay.render(target)

    image = target.toImage()
    old_rendered = image.pixelColor(old_center)
    new_rendered = image.pixelColor(new_center)
    assert old_rendered == QColor("#FFFFFF")
    assert new_rendered.red() > new_rendered.green() + 80


def test_adding_shape_turns_off_freehand_mode(
    qtbot,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.freehand_action.setChecked(True)
    window.editor_view.text_box_overlay.set_freehand_mode(True)

    window._disable_freehand_mode()

    assert not window.freehand_action.isChecked()
    assert not window.editor_view.text_box_overlay._draw_mode


def test_selected_freehand_does_not_draw_selection_box(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    freehand = FreehandElement(
        element_id="free-1",
        source_page=0,
        points=((0.2, 0.2), (0.3, 0.3), (0.4, 0.2)),
    )
    selection_calls: list[bool] = []
    original = overlay._paint_selection

    def capture_selection(painter, rect, *, resizable=True):  # type: ignore[no-untyped-def]
        selection_calls.append(resizable)
        original(painter, rect, resizable=resizable)

    monkeypatch.setattr(overlay, "_paint_selection", capture_selection)
    overlay.show_elements(QSizeF(600, 800), (freehand,), freehand.element_id)
    target = QPixmap(overlay.size())
    target.fill(QColor("#FFFFFF"))

    overlay.render(target)

    assert selection_calls == []


def test_text_box_overlay_tracks_vertical_scroll(
    qtbot,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    class _FakeScrollBar:
        def __init__(self, value: int) -> None:
            self._value = value

        def value(self) -> int:
            return self._value

    class _FakeNavigator:
        def currentPage(self) -> int:
            return 0

    class _FakePdfView:
        def __init__(self) -> None:
            self._horizontal = _FakeScrollBar(0)
            self._vertical = _FakeScrollBar(0)
            self._navigator = _FakeNavigator()

        def horizontalScrollBar(self) -> _FakeScrollBar:
            return self._horizontal

        def verticalScrollBar(self) -> _FakeScrollBar:
            return self._vertical

        def pageNavigator(self) -> _FakeNavigator:
            return self._navigator

    parent = QWidget()
    qtbot.addWidget(parent)
    parent.resize(900, 700)
    parent.show()
    overlay = TextBoxEditorOverlay(parent)
    overlay.setGeometry(parent.rect())
    fake_view = _FakePdfView()
    monkeypatch.setattr(overlay, "_pdf_view", lambda: fake_view)
    element = TextBoxElement(
        element_id="txt-1",
        source_page=0,
        text="Texto fixo",
        x=0.2,
        y=0.2,
        width=0.25,
        height=0.12,
        font_size=16,
    )

    overlay.show_elements(QSizeF(595, 842), (element,), element.element_id)
    top_before = overlay._box_rect().top()
    fake_view._vertical._value = 120
    overlay.update()
    top_after = overlay._box_rect().top()

    assert top_after == pytest.approx(top_before - 120)
