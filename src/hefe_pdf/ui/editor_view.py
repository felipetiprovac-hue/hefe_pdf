from __future__ import annotations

from PySide6.QtCore import (
    QEvent,
    QMargins,
    QPoint,
    QPointF,
    QRectF,
    QSignalBlocker,
    QSizeF,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QTextOption,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    TextBoxElement,
    VisualElement,
)
from hefe_pdf.resources.icons import action_icon
from hefe_pdf.resources.styles.theme import COLORS
from hefe_pdf.ui.widgets.thumbnail_list import ThumbnailList


class InlineTextBoxEdit(QPlainTextEdit):
    editingFinished = Signal(str)
    appUndoRequested = Signal()
    appRedoRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suppress_next_focus_finish = False

    def suppress_next_focus_finish(self) -> None:
        self._suppress_next_focus_finish = True

    def focusOutEvent(self, event) -> None:  # noqa: N802
        if self._suppress_next_focus_finish:
            self._suppress_next_focus_finish = False
        else:
            self.editingFinished.emit(self.toPlainText().strip())
        super().focusOutEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Z:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.appRedoRequested.emit()
            else:
                self.appUndoRequested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class TextBoxEditorOverlay(QWidget):
    boxMoved = Signal(float, float, float, float)
    elementMoved = Signal(str, float, float, float, float)
    elementSelected = Signal(str)
    elementDeselected = Signal()
    elementDeleted = Signal(str)
    freehandCreated = Signal(object)
    textEdited = Signal(str)
    undoRequested = Signal()
    redoRequested = Signal()

    def __init__(self, parent: QWidget, document: QPdfDocument | None = None) -> None:
        super().__init__(parent)
        self._document = document
        self._page_size = QSizeF()
        self._page_index = 0
        self._box: QRectF | None = None
        self._elements: tuple[VisualElement, ...] = ()
        self._active_id: str | None = None
        self._draw_mode = False
        self._freehand_color = "#2F80ED"
        self._freehand_stroke_width = 2.2
        self._freehand_points: list[tuple[float, float]] = []
        self._image_cache: dict[str, QPixmap] = {}
        self._syncing_editor = False
        self._dragging = False
        self._resizing = False
        self._resize_anchor: str | None = None
        self._drag_start = QPoint()
        self._box_start = QRectF()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self._editor = InlineTextBoxEdit(self)
        self._editor.setObjectName("inlineTextBoxEditor")
        self._editor.setFrameShape(QFrame.Shape.NoFrame)
        self._editor.setPlaceholderText("Digite aqui")
        self._editor.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._editor.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._editor.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self._editor.textChanged.connect(self._fit_box_to_text)
        self._editor.editingFinished.connect(self._emit_text_edited)
        self._editor.appUndoRequested.connect(self.undoRequested)
        self._editor.appRedoRequested.connect(self.redoRequested)
        self._editor.hide()
        self.hide()
        parent.installEventFilter(self)

    def show_box(
        self,
        page_size: QSizeF,
        element: TextBoxElement | None,
        *,
        page_index: int = 0,
    ) -> None:
        elements: tuple[VisualElement, ...] = (element,) if element is not None else ()
        self.show_elements(
            page_size,
            elements,
            element.element_id if element is not None else None,
            page_index=page_index,
        )

    def show_elements(
        self,
        page_size: QSizeF,
        elements: tuple[VisualElement, ...],
        active_id: str | None,
        *,
        page_index: int = 0,
    ) -> None:
        previous_active_id = self._active_id
        if previous_active_id != active_id and self._editor.hasFocus():
            self._editor.suppress_next_focus_finish()
        self._page_size = page_size
        self._page_index = page_index
        self._elements = elements
        self._active_id = active_id
        active = self._active_element()
        self._box = self._element_box(active) if active is not None else None
        self._syncing_editor = True
        if isinstance(active, TextBoxElement):
            blocker = QSignalBlocker(self._editor)
            self._editor.setPlainText(active.text)
            self._editor.setStyleSheet(
                "QPlainTextEdit#inlineTextBoxEditor {"
                "background: transparent;"
                f"color: {active.color};"
                "border: 0;"
                "padding: 2px;"
                f"font-size: {active.font_size}pt;"
                "}"
            )
            should_focus_editor = not self._editor.hasFocus() and active.text == "Texto"
            del blocker
        else:
            should_focus_editor = False
        self.setVisible(bool(elements) or self._draw_mode)
        self._editor.setVisible(isinstance(active, TextBoxElement))
        self._syncing_editor = False
        self._position_editor()
        self.raise_()
        self.update()
        if should_focus_editor:
            QTimer.singleShot(0, self._focus_editor)

    def current_box(self) -> tuple[float, float, float, float] | None:
        if self._box is None:
            return None
        return (self._box.x(), self._box.y(), self._box.width(), self._box.height())

    def current_text(self) -> str:
        return self._editor.toPlainText().strip()

    def _emit_text_edited(self, text: str) -> None:
        if not self._syncing_editor:
            self.textEdited.emit(text)

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if watched is self.parent() and event.type() == QEvent.Type.Resize:
            self.setGeometry(self.parentWidget().rect())
            self._position_editor()
            self.update()
        return super().eventFilter(watched, event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        if not self._elements and not self._freehand_points:
            return
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            for element in self._elements:
                self._paint_element(painter, element)
            if self._freehand_points:
                self._paint_freehand_points(
                    painter,
                    tuple(self._freehand_points),
                    self._freehand_color,
                    self._freehand_stroke_width,
                )
            if self._box is not None:
                self._paint_selection(painter, self._box_rect())
        finally:
            painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._draw_mode:
            point = self._normalized_point(event.position())
            if point is None:
                return
            self._freehand_points = [point]
            event.accept()
            return
        element = self._element_at(event.position())
        if element is None:
            if self._active_id is not None:
                self._active_id = None
                self._box = None
                self._editor.hide()
                self.elementDeselected.emit()
                self.update()
                event.accept()
            return
        self._active_id = element.element_id
        self.elementSelected.emit(element.element_id)
        self._box = self._element_box(element)
        if self._box is None:
            self.update()
            event.accept()
            return
        box_rect = self._box_rect()
        self._resize_anchor = self._resize_handle_at(event.position(), box_rect)
        self._resizing = self._resize_anchor is not None
        self._dragging = True
        self._drag_start = event.position().toPoint()
        self._box_start = QRectF(self._box)
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._draw_mode and self._freehand_points:
            point = self._normalized_point(event.position())
            if point is not None:
                self._freehand_points.append(point)
                self.update()
            return
        if self._box is None:
            return
        if not self._dragging:
            resize_anchor = self._resize_handle_at(event.position(), self._box_rect())
            self.setCursor(
                self._resize_cursor(resize_anchor)
                if resize_anchor is not None
                else Qt.CursorShape.OpenHandCursor
                if self._box_rect().contains(event.position())
                else Qt.CursorShape.ArrowCursor
            )
            return
        page_rect = self._page_rect()
        if page_rect.width() <= 0 or page_rect.height() <= 0:
            return
        delta = event.position().toPoint() - self._drag_start
        if self._resizing:
            active = self._active_element()
            if isinstance(active, ImageElement):
                self._resize_image_box(delta, page_rect, active.aspect_ratio)
            else:
                self._resize_box(delta, page_rect)
                if isinstance(active, TextBoxElement):
                    self._fit_text_box_height_to_current_width(page_rect)
        else:
            x = self._box_start.x() + delta.x() / page_rect.width()
            y = self._box_start.y() + delta.y() / page_rect.height()
            self._box.moveTo(
                self._clamp(x, 0.0, 1.0 - self._box.width()),
                self._clamp(y, 0.0, 1.0 - self._box.height()),
            )
        self._position_editor()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._draw_mode and self._freehand_points:
            if len(self._freehand_points) >= 2:
                self.freehandCreated.emit(tuple(self._freehand_points))
            self._freehand_points = []
            self.update()
            event.accept()
            return
        if self._dragging and self._box is not None:
            if self._active_id is None:
                self.boxMoved.emit(
                    self._box.x(),
                    self._box.y(),
                    self._box.width(),
                    self._box.height(),
                )
            else:
                self.elementMoved.emit(
                    self._active_id,
                    self._box.x(),
                    self._box.y(),
                    self._box.width(),
                    self._box.height(),
                )
        self._dragging = False
        self._resizing = False
        self._resize_anchor = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        event.accept()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Z:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.redoRequested.emit()
            else:
                self.undoRequested.emit()
            event.accept()
            return
        if event.key() in {Qt.Key.Key_Delete, Qt.Key.Key_Backspace} and self._active_id:
            self.elementDeleted.emit(self._active_id)
            event.accept()
            return
        super().keyPressEvent(event)

    def _page_rect(self) -> QRectF:
        pdf_rect = self._pdf_page_rect()
        if pdf_rect is not None:
            return pdf_rect

        viewport = self.rect().adjusted(30, 30, -30, -30)
        if self._page_size.isEmpty() or viewport.isEmpty():
            return QRectF(viewport)
        aspect = self._page_size.width() / max(1.0, self._page_size.height())
        width = viewport.width()
        height = int(width / aspect)
        if height > viewport.height():
            height = viewport.height()
            width = int(height * aspect)
        left = viewport.left() + (viewport.width() - width) / 2
        top = viewport.top() + (viewport.height() - height) / 2
        pdf_view = self._pdf_view()
        if pdf_view is not None:
            left -= float(pdf_view.horizontalScrollBar().value())
            top -= float(pdf_view.verticalScrollBar().value())
        return QRectF(left, top, width, height)

    def _pdf_page_rect(self) -> QRectF | None:
        pdf_view = self._pdf_view()
        if pdf_view is None or self.rect().isEmpty():
            return None
        try:
            document = pdf_view.document()
        except AttributeError:
            document = self._document
        if document is None:
            document = self._document
        if document is None:
            return None
        try:
            page_count = document.pageCount()
        except (AttributeError, RuntimeError):
            return None
        if not 0 <= self._page_index < page_count:
            return None

        margins = pdf_view.documentMargins()
        spacing = pdf_view.pageSpacing()
        available_width = max(
            1.0,
            self.width() - margins.left() - margins.right(),
        )
        available_height = max(1.0, self.height() - spacing)
        zoom_mode = pdf_view.zoomMode()
        zoom_factor = pdf_view.zoomFactor()
        dpi_scale_x = pdf_view.logicalDpiX() / 72.0
        dpi_scale_y = pdf_view.logicalDpiY() / 72.0

        displayed_sizes: list[QSizeF] = []
        for page in range(page_count):
            point_size = document.pagePointSize(page)
            if not point_size.isValid() or point_size.isEmpty():
                return None
            if zoom_mode == QPdfView.ZoomMode.FitToWidth:
                scale = available_width / point_size.width()
                displayed = QSizeF(
                    point_size.width() * scale,
                    point_size.height() * scale,
                )
            elif zoom_mode == QPdfView.ZoomMode.FitInView:
                scale = min(
                    available_width / point_size.width(),
                    available_height / point_size.height(),
                )
                displayed = QSizeF(
                    point_size.width() * scale,
                    point_size.height() * scale,
                )
            else:
                displayed = QSizeF(
                    point_size.width() * zoom_factor * dpi_scale_x,
                    point_size.height() * zoom_factor * dpi_scale_y,
                )
            displayed_sizes.append(displayed)

        page_size = displayed_sizes[self._page_index]
        content_width = max(
            available_width,
            max(size.width() for size in displayed_sizes),
        )
        left = (
            margins.left()
            + (content_width - page_size.width()) / 2
            - pdf_view.horizontalScrollBar().value()
        )
        top = margins.top() + sum(
            size.height() + spacing for size in displayed_sizes[: self._page_index]
        )
        top -= pdf_view.verticalScrollBar().value()
        return QRectF(left, top, page_size.width(), page_size.height())

    def _resize_image_box(self, delta: QPoint, page_rect: QRectF, aspect_ratio: float) -> None:
        if self._box is None:
            return
        ratio = max(0.01, aspect_ratio)
        start_width = max(1.0, self._box_start.width() * page_rect.width())
        start_height = max(1.0, self._box_start.height() * page_rect.height())
        horizontal_scale = (start_width + delta.x()) / start_width
        vertical_scale = (start_height + delta.y()) / start_height
        scale = (
            horizontal_scale
            if abs(horizontal_scale - 1.0) >= abs(vertical_scale - 1.0)
            else vertical_scale
        )
        desired_width = start_width * scale
        minimum_width = max(0.03 * page_rect.width(), 0.03 * page_rect.height() * ratio)
        maximum_width = min(
            (1.0 - self._box.x()) * page_rect.width(),
            (1.0 - self._box.y()) * page_rect.height() * ratio,
        )
        target_width = self._clamp(desired_width, minimum_width, maximum_width)
        self._box.setWidth(target_width / page_rect.width())
        self._box.setHeight((target_width / ratio) / page_rect.height())

    def _resize_box(self, delta: QPoint, page_rect: QRectF) -> None:
        if self._box is None or self._resize_anchor is None:
            return
        delta_x = delta.x() / page_rect.width()
        delta_y = delta.y() / page_rect.height()
        left = self._box_start.left()
        top = self._box_start.top()
        right = self._box_start.right()
        bottom = self._box_start.bottom()
        minimum = 0.03

        if "left" in self._resize_anchor:
            left = self._clamp(left + delta_x, 0.0, right - minimum)
        if "right" in self._resize_anchor:
            right = self._clamp(right + delta_x, left + minimum, 1.0)
        if "top" in self._resize_anchor:
            top = self._clamp(top + delta_y, 0.0, bottom - minimum)
        if "bottom" in self._resize_anchor:
            bottom = self._clamp(bottom + delta_y, top + minimum, 1.0)

        self._box = QRectF(left, top, right - left, bottom - top)

    def _box_rect(self) -> QRectF:
        if self._box is None:
            return QRectF()
        page_rect = self._page_rect()
        return QRectF(
            page_rect.left() + self._box.x() * page_rect.width(),
            page_rect.top() + self._box.y() * page_rect.height(),
            self._box.width() * page_rect.width(),
            self._box.height() * page_rect.height(),
        )

    def _pdf_view(self) -> QPdfView | None:
        viewport = self.parentWidget()
        if viewport is None:
            return None
        pdf_view = viewport.parentWidget()
        return pdf_view if isinstance(pdf_view, QPdfView) else None

    def set_freehand_mode(self, enabled: bool) -> None:
        self._draw_mode = enabled
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor)
        self.setVisible(enabled or bool(self._elements))
        if enabled:
            self.raise_()
            self.setFocus(Qt.FocusReason.OtherFocusReason)

    def set_freehand_style(self, *, color: str, stroke_width: float = 2.2) -> None:
        self._freehand_color = color
        self._freehand_stroke_width = stroke_width
        if self._freehand_points:
            self.update()

    def _active_element(self) -> VisualElement | None:
        for element in self._elements:
            if element.element_id == self._active_id:
                return element
        return None

    @staticmethod
    def _element_box(element: VisualElement | None) -> QRectF | None:
        if element is None or isinstance(element, FreehandElement):
            return None
        return QRectF(element.x, element.y, element.width, element.height)

    def _element_rect(self, element: VisualElement) -> QRectF:
        box = self._paint_box(element)
        if box is None:
            return QRectF()
        page_rect = self._page_rect()
        return QRectF(
            page_rect.left() + box.x() * page_rect.width(),
            page_rect.top() + box.y() * page_rect.height(),
            box.width() * page_rect.width(),
            box.height() * page_rect.height(),
        )

    def _paint_box(self, element: VisualElement) -> QRectF | None:
        if (
            element.element_id == self._active_id
            and self._box is not None
            and not isinstance(element, FreehandElement)
        ):
            return QRectF(self._box)
        box = self._element_box(element)
        if box is None:
            points = element.points if isinstance(element, FreehandElement) else ()
            if not points:
                return None
            min_x = min(point[0] for point in points)
            max_x = max(point[0] for point in points)
            min_y = min(point[1] for point in points)
            max_y = max(point[1] for point in points)
            box = QRectF(min_x, min_y, max(0.01, max_x - min_x), max(0.01, max_y - min_y))
        return box

    def _element_at(self, point: QPointF) -> VisualElement | None:
        for element in reversed(self._elements):
            rect = self._element_rect(element).adjusted(-5, -5, 5, 5)
            if rect.contains(point):
                return element
        return None

    def _normalized_point(self, point: QPointF) -> tuple[float, float] | None:
        page_rect = self._page_rect()
        if not page_rect.contains(point):
            return None
        return (
            self._clamp((point.x() - page_rect.left()) / page_rect.width(), 0.0, 0.98),
            self._clamp((point.y() - page_rect.top()) / page_rect.height(), 0.0, 0.98),
        )

    def _paint_element(self, painter: QPainter, element: VisualElement) -> None:
        rect = self._element_rect(element)
        if rect.isEmpty():
            return
        if isinstance(element, TextBoxElement):
            if element.element_id == self._active_id:
                return
            text_rect = rect.adjusted(6, 6, -6, -6)
            painter.save()
            painter.setPen(QColor(element.color))
            font = QFont()
            font.setPointSize(element.font_size)
            painter.setFont(font)
            alignment = Qt.AlignmentFlag.AlignTop
            if element.alignment == "center":
                alignment |= Qt.AlignmentFlag.AlignHCenter
            elif element.alignment == "right":
                alignment |= Qt.AlignmentFlag.AlignRight
            else:
                alignment |= Qt.AlignmentFlag.AlignLeft
            painter.drawText(
                text_rect,
                alignment | Qt.TextFlag.TextWordWrap,
                element.text,
            )
            painter.restore()
            return
        if isinstance(element, ImageElement):
            cache_key = str(element.path)
            pixmap = self._image_cache.get(cache_key)
            if pixmap is None:
                pixmap = QPixmap(cache_key)
                self._image_cache[cache_key] = pixmap
            if not pixmap.isNull():
                painter.drawPixmap(rect.toRect(), pixmap)
            return
        if isinstance(element, ShapeElement):
            color = QColor(element.color)
            pen = QPen(color, element.stroke_width)
            fill_color = QColor(element.color)
            painter.setPen(pen)
            painter.setBrush(fill_color if element.filled else Qt.BrushStyle.NoBrush)
            if element.kind == "highlight":
                fill = QColor(element.color)
                fill.setAlpha(95)
                painter.fillRect(rect, fill)
            elif element.kind == "ellipse":
                painter.drawEllipse(rect)
            elif element.kind == "triangle":
                path = QPainterPath()
                path.moveTo(rect.center().x(), rect.top())
                path.lineTo(rect.right(), rect.bottom())
                path.lineTo(rect.left(), rect.bottom())
                path.closeSubpath()
                painter.drawPath(path)
            elif element.kind == "diamond":
                path = QPainterPath()
                path.moveTo(rect.center().x(), rect.top())
                path.lineTo(rect.right(), rect.center().y())
                path.lineTo(rect.center().x(), rect.bottom())
                path.lineTo(rect.left(), rect.center().y())
                path.closeSubpath()
                painter.drawPath(path)
            elif element.kind == "line":
                painter.drawLine(rect.topLeft(), rect.bottomRight())
            elif element.kind == "arrow":
                painter.drawLine(rect.topLeft(), rect.bottomRight())
                painter.drawLine(
                    rect.bottomRight(),
                    QPointF(rect.right() - rect.width() * 0.24, rect.bottom()),
                )
                painter.drawLine(
                    rect.bottomRight(),
                    QPointF(rect.right(), rect.bottom() - rect.height() * 0.45),
                )
            else:
                painter.drawRoundedRect(rect, 3, 3)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            return
        if isinstance(element, FreehandElement):
            self._paint_freehand_points(
                painter,
                element.points,
                element.color,
                element.stroke_width,
            )

    def _paint_freehand_points(
        self,
        painter: QPainter,
        points: tuple[tuple[float, float], ...],
        color: str = "#2F80ED",
        stroke_width: float = 2.0,
    ) -> None:
        if len(points) < 2:
            return
        page_rect = self._page_rect()
        painter.setPen(QPen(QColor(color), stroke_width))
        previous = QPointF(
            page_rect.left() + points[0][0] * page_rect.width(),
            page_rect.top() + points[0][1] * page_rect.height(),
        )
        for x, y in points[1:]:
            current = QPointF(
                page_rect.left() + x * page_rect.width(),
                page_rect.top() + y * page_rect.height(),
            )
            painter.drawLine(previous, current)
            previous = current

    def _paint_selection(self, painter: QPainter, rect: QRectF, *, resizable: bool = True) -> None:
        pen = QPen(QColor("#2F80ED"), 2)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawRoundedRect(rect, 5, 5)
        if resizable:
            for handle_rect in self._resize_handle_rects(rect).values():
                painter.fillRect(handle_rect, QColor("#2F80ED"))

    def _resize_handle_rects(self, rect: QRectF) -> dict[str, QRectF]:
        active = self._active_element()
        if isinstance(active, ImageElement):
            return {"bottom-right": self._resize_handle_rect(rect)}

        handle_size = 14.0
        half = handle_size / 2
        return {
            "top-left": QRectF(rect.left() - half, rect.top() - half, handle_size, handle_size),
            "top-right": QRectF(rect.right() - half, rect.top() - half, handle_size, handle_size),
            "bottom-left": QRectF(
                rect.left() - half,
                rect.bottom() - half,
                handle_size,
                handle_size,
            ),
            "bottom-right": QRectF(
                rect.right() - half,
                rect.bottom() - half,
                handle_size,
                handle_size,
            ),
        }

    def _resize_handle_at(self, point: QPointF, rect: QRectF) -> str | None:
        for anchor, handle_rect in self._resize_handle_rects(rect).items():
            if handle_rect.contains(point):
                return anchor
        return None

    @staticmethod
    def _resize_cursor(anchor: str | None) -> Qt.CursorShape:
        if anchor in {"top-left", "bottom-right"}:
            return Qt.CursorShape.SizeFDiagCursor
        return Qt.CursorShape.SizeBDiagCursor

    @staticmethod
    def _resize_handle_rect(rect: QRectF) -> QRectF:
        return QRectF(rect.right() - 14, rect.bottom() - 14, 14, 14)

    def _position_editor(self) -> None:
        if self._box is None:
            self._editor.hide()
            return
        box_rect = self._box_rect()
        editor_rect = box_rect.adjusted(6, 6, -6, -6).toRect()
        self._editor.setGeometry(editor_rect)

    def _focus_editor(self) -> None:
        if self._box is None or not self._editor.isVisible():
            return
        self._editor.setFocus(Qt.FocusReason.OtherFocusReason)
        self._editor.selectAll()

    def _fit_box_to_text(self) -> None:
        if self._box is None:
            return
        page_rect = self._page_rect()
        if page_rect.width() <= 0 or page_rect.height() <= 0:
            return

        metrics = self._editor.fontMetrics()
        lines = self._editor.toPlainText().splitlines() or [self._editor.placeholderText()]
        text_widths = [metrics.horizontalAdvance(line or " ") for line in lines]
        max_text_width = max(1, int(page_rect.width() * 0.58))
        visual_lines = 0
        for line_width in text_widths:
            visual_lines += max(1, int((line_width - 1) / max_text_width) + 1)

        desired_width = max(text_widths, default=0) + 34
        desired_height = metrics.lineSpacing() * visual_lines + 42
        min_width = 125
        min_height = 56
        max_width = int(page_rect.width() * 0.62)
        max_height = int(page_rect.height() * 0.46)

        width = self._clamp(desired_width, min_width, max_width) / page_rect.width()
        height = self._clamp(desired_height, min_height, max_height) / page_rect.height()
        width = min(width, 0.98 - self._box.x())
        height = min(height, 0.98 - self._box.y())
        self._box.setWidth(max(0.01, width))
        self._box.setHeight(max(0.01, height))
        self._position_editor()
        self.update()

    def _fit_text_box_height_to_current_width(self, page_rect: QRectF) -> None:
        if self._box is None or page_rect.width() <= 0 or page_rect.height() <= 0:
            return
        metrics = self._editor.fontMetrics()
        text_width = max(1.0, self._box.width() * page_rect.width() - 12)
        visual_lines = 0
        for line in self._editor.toPlainText().splitlines() or [self._editor.placeholderText()]:
            line_width = max(1, metrics.horizontalAdvance(line or " "))
            visual_lines += max(1, int((line_width - 1) / text_width) + 1)
        desired_height = metrics.lineSpacing() * visual_lines + 18
        minimum_height = 0.03 * page_rect.height()
        target_height = self._clamp(
            desired_height,
            minimum_height,
            (1.0 - self._box.y()) * page_rect.height(),
        )
        if target_height > self._box.height() * page_rect.height():
            self._box.setHeight(target_height / page_rect.height())

    @staticmethod
    def _clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(value, maximum))


class EditorView(QWidget):
    def __init__(self, document: QPdfDocument, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("editorView")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        splitter = QSplitter(self)
        splitter.setChildrenCollapsible(False)
        splitter.setHandleWidth(7)

        thumbnail_panel = QFrame(splitter)
        thumbnail_panel.setObjectName("thumbnailPanel")
        thumbnail_panel.setMinimumWidth(218)
        thumbnail_panel.setMaximumWidth(290)
        panel_layout = QVBoxLayout(thumbnail_panel)
        panel_layout.setContentsMargins(12, 14, 10, 10)
        panel_layout.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(8)
        header_icon = QLabel(thumbnail_panel)
        header_icon.setPixmap(action_icon("pages").pixmap(19, 19))
        header.addWidget(header_icon)
        title = QLabel("Páginas", thumbnail_panel)
        title.setObjectName("sectionTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.page_count_label = QLabel("0 páginas", thumbnail_panel)
        self.page_count_label.setObjectName("pageCountBadge")
        header.addWidget(self.page_count_label)
        panel_layout.addLayout(header)

        selection_hint = QLabel("Ctrl ou Shift para selecionar várias", thumbnail_panel)
        selection_hint.setObjectName("panelHint")
        panel_layout.addWidget(selection_hint)
        self.thumbnails = ThumbnailList(thumbnail_panel)
        panel_layout.addWidget(self.thumbnails, 1)

        self.pdf_view = QPdfView(splitter)
        self.pdf_view.setObjectName("pdfView")
        self.pdf_view.setAccessibleName("Visualizador do documento PDF")
        self.pdf_view.setDocument(document)
        self.pdf_view.setDocumentMargins(QMargins(30, 30, 30, 30))
        self.pdf_view.setPageSpacing(17)
        self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
        self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        canvas_color = QColor(COLORS["canvas"])
        canvas_palette = self.pdf_view.palette()
        for role in (
            QPalette.ColorRole.Base,
            QPalette.ColorRole.Window,
            QPalette.ColorRole.Dark,
        ):
            canvas_palette.setColor(role, canvas_color)
        self.pdf_view.setPalette(canvas_palette)
        self.pdf_view.viewport().setPalette(canvas_palette)
        self.pdf_view.viewport().setAutoFillBackground(True)
        self.text_box_overlay = TextBoxEditorOverlay(self.pdf_view.viewport(), document)
        self.pdf_view.horizontalScrollBar().valueChanged.connect(self.text_box_overlay.update)
        self.pdf_view.verticalScrollBar().valueChanged.connect(self.text_box_overlay.update)

        splitter.addWidget(thumbnail_panel)
        splitter.addWidget(self.pdf_view)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([236, 1044])
        layout.addWidget(splitter)

    def set_pages(
        self,
        labels: list[str],
        page_ids: list[int] | None = None,
        *,
        selected_pages: set[int] | None = None,
        current_page: int = 0,
    ) -> None:
        self.thumbnails.set_pages(
            labels,
            page_ids,
            selected_pages=selected_pages,
            current_page=current_page,
        )
        noun = "página" if len(labels) == 1 else "páginas"
        self.page_count_label.setText(f"{len(labels)} {noun}")

    def clear_document(self) -> None:
        self.thumbnails.clear_pages()
        self.page_count_label.setText("0 páginas")
