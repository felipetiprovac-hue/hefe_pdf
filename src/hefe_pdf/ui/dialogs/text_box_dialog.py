from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, Slot
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet
from hefe_pdf.ui.widgets import StepSpinBox


class TextBoxPlacementPreview(QWidget):
    """Page preview with a draggable normalized text box rectangle."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._box = QRectF(0.12, 0.42, 0.76, 0.16)
        self._drag_mode = ""
        self._drag_start = QPoint()
        self._box_start = QRectF(self._box)
        self.setMinimumSize(360, 260)
        self.setMouseTracking(True)
        self.setAccessibleName("Previa de posicionamento da caixa de texto")

    @property
    def normalized_box(self) -> tuple[float, float, float, float]:
        return (self._box.x(), self._box.y(), self._box.width(), self._box.height())

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.fillRect(self.rect(), QColor("#EAF0F8"))

            page_rect = self._page_rect()
            painter.fillRect(page_rect, QColor("#FFFFFF"))
            if not self._pixmap.isNull():
                painter.drawPixmap(page_rect, self._pixmap, QRectF(self._pixmap.rect()))

            box_rect = self._box_rect()
            painter.fillRect(box_rect, QColor(47, 128, 237, 42))
            pen = QPen(QColor("#2F80ED"), 2)
            pen.setStyle(Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.drawRoundedRect(box_rect, 5, 5)
            painter.fillRect(self._handle_rect(box_rect), QColor("#2F80ED"))

            painter.setPen(QColor("#174A7E"))
            painter.drawText(
                box_rect.adjusted(8, 8, -8, -8),
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
                "Arraste esta caixa",
            )
        finally:
            painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        box_rect = self._box_rect()
        if self._handle_rect(box_rect).contains(event.position().toPoint()):
            self._drag_mode = "resize"
        elif box_rect.contains(event.position().toPoint()):
            self._drag_mode = "move"
        else:
            return
        self._drag_start = event.position().toPoint()
        self._box_start = QRectF(self._box)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if not self._drag_mode:
            box_rect = self._box_rect()
            cursor = (
                Qt.CursorShape.SizeFDiagCursor
                if self._handle_rect(box_rect).contains(event.position().toPoint())
                else Qt.CursorShape.SizeAllCursor
                if box_rect.contains(event.position().toPoint())
                else Qt.CursorShape.ArrowCursor
            )
            self.setCursor(cursor)
            return

        page_rect = self._page_rect()
        if page_rect.width() <= 0 or page_rect.height() <= 0:
            return
        delta = event.position().toPoint() - self._drag_start
        dx = delta.x() / page_rect.width()
        dy = delta.y() / page_rect.height()
        if self._drag_mode == "move":
            self._box.moveTo(
                self._clamp(self._box_start.x() + dx, 0.0, 1.0 - self._box_start.width()),
                self._clamp(self._box_start.y() + dy, 0.0, 1.0 - self._box_start.height()),
            )
        elif self._drag_mode == "resize":
            self._box.setWidth(self._clamp(self._box_start.width() + dx, 0.08, 1.0 - self._box.x()))
            self._box.setHeight(
                self._clamp(self._box_start.height() + dy, 0.05, 1.0 - self._box.y())
            )
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self._drag_mode = ""
        event.accept()

    def _page_rect(self) -> QRectF:
        if self._pixmap.isNull():
            aspect = 0.707
        else:
            aspect = self._pixmap.width() / max(1, self._pixmap.height())
        margin = 14
        available = self.rect().adjusted(margin, margin, -margin, -margin)
        width = available.width()
        height = int(width / aspect)
        if height > available.height():
            height = available.height()
            width = int(height * aspect)
        left = available.left() + (available.width() - width) / 2
        top = available.top() + (available.height() - height) / 2
        return QRectF(left, top, width, height)

    def _box_rect(self) -> QRectF:
        page_rect = self._page_rect()
        return QRectF(
            page_rect.left() + self._box.x() * page_rect.width(),
            page_rect.top() + self._box.y() * page_rect.height(),
            self._box.width() * page_rect.width(),
            self._box.height() * page_rect.height(),
        )

    @staticmethod
    def _handle_rect(box_rect: QRectF) -> QRectF:
        size = 13
        return QRectF(box_rect.right() - size, box_rect.bottom() - size, size, size)

    @staticmethod
    def _clamp(value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(value, maximum))


class TextBoxDialog(QDialog):
    """Collect a first-positioned text box for the active PDF page."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        document: QPdfDocument,
        page_count: int,
        current_page: int = 0,
    ) -> None:
        super().__init__(parent)
        if page_count < 1:
            raise ValueError("O documento deve ter pelo menos uma pagina.")
        self.page_count = page_count
        self._document = document

        self.setObjectName("textBoxDialog")
        self.setWindowTitle("Caixa de texto")
        self.setModal(False)
        self.setMinimumSize(720, 560)
        self.resize(820, 640)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(13)

        title = QLabel("Caixa de texto", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            "Digite o texto e arraste a caixa azul na previa da pagina para escolher "
            "onde ela sera colocada.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        text_card = QFrame(self)
        text_card.setObjectName("dialogCard")
        text_layout = QVBoxLayout(text_card)
        text_layout.setContentsMargins(16, 14, 16, 16)
        text_layout.setSpacing(8)
        text_title = QLabel("Texto", text_card)
        text_title.setObjectName("dialogSectionTitle")
        text_layout.addWidget(text_title)
        self.text_edit = QPlainTextEdit(text_card)
        self.text_edit.setObjectName("visualTextField")
        self.text_edit.setAccessibleName("Texto da caixa")
        self.text_edit.setPlaceholderText("Digite o texto que sera colocado na pagina")
        self.text_edit.setMinimumHeight(100)
        text_layout.addWidget(self.text_edit)
        root.addWidget(text_card)

        placement_card = QFrame(self)
        placement_card.setObjectName("dialogCard")
        placement_layout = QVBoxLayout(placement_card)
        placement_layout.setContentsMargins(16, 14, 16, 16)
        placement_layout.setSpacing(8)
        placement_title = QLabel("Posicao na pagina", placement_card)
        placement_title.setObjectName("dialogSectionTitle")
        placement_layout.addWidget(placement_title)
        placement_hint = QLabel(
            "Arraste a caixa azul para mover. Use o quadrado no canto inferior direito "
            "para ajustar o tamanho.",
            placement_card,
        )
        placement_hint.setObjectName("dialogHint")
        placement_hint.setWordWrap(True)
        placement_layout.addWidget(placement_hint)
        self.placement_preview = TextBoxPlacementPreview(placement_card)
        placement_layout.addWidget(self.placement_preview)
        root.addWidget(placement_card, 1)

        options_card = QFrame(self)
        options_card.setObjectName("dialogCard")
        options_layout = QGridLayout(options_card)
        options_layout.setContentsMargins(16, 14, 16, 16)
        options_layout.setHorizontalSpacing(12)
        options_layout.setVerticalSpacing(10)

        options_title = QLabel("Posicao e estilo", options_card)
        options_title.setObjectName("dialogSectionTitle")
        options_layout.addWidget(options_title, 0, 0, 1, 2)

        page_label = QLabel("Pagina:", options_card)
        self.page_spin = StepSpinBox(options_card)
        self.page_spin.setObjectName("numberField")
        self.page_spin.setRange(1, page_count)
        self.page_spin.setValue(max(1, min(current_page + 1, page_count)))
        page_label.setBuddy(self.page_spin)
        options_layout.addWidget(page_label, 1, 0)
        options_layout.addWidget(self.page_spin, 1, 1)

        alignment_label = QLabel("Alinhamento:", options_card)
        self.alignment_combo = QComboBox(options_card)
        self.alignment_combo.addItem("Esquerda", "left")
        self.alignment_combo.addItem("Centro", "center")
        self.alignment_combo.addItem("Direita", "right")
        alignment_label.setBuddy(self.alignment_combo)
        options_layout.addWidget(alignment_label, 2, 0)
        options_layout.addWidget(self.alignment_combo, 2, 1)

        font_label = QLabel("Tamanho:", options_card)
        self.font_spin = StepSpinBox(options_card)
        self.font_spin.setObjectName("numberField")
        self.font_spin.setRange(6, 96)
        self.font_spin.setValue(14)
        font_label.setBuddy(self.font_spin)
        options_layout.addWidget(font_label, 3, 0)
        options_layout.addWidget(self.font_spin, 3, 1)
        root.addWidget(options_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        root.addWidget(self.validation_label)
        root.addStretch(1)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Adicionar texto", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.text_edit.textChanged.connect(self._update_controls)
        self.page_spin.valueChanged.connect(self._render_page_preview)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self._render_page_preview()
        self._update_controls()

    @property
    def text(self) -> str:
        return self.text_edit.toPlainText().strip()

    @property
    def page_index(self) -> int:
        return self.page_spin.value() - 1

    @property
    def geometry(self) -> tuple[float, float, float, float]:
        return self.placement_preview.normalized_box

    @property
    def font_size(self) -> int:
        return int(self.font_spin.value())

    @property
    def alignment(self) -> str:
        return str(self.alignment_combo.currentData())

    def accept(self) -> None:
        self._update_controls()
        if not self.accept_button.isEnabled():
            return
        super().accept()

    @Slot()
    def _update_controls(self) -> None:
        ready = bool(self.text)
        self.accept_button.setEnabled(ready)
        if ready:
            self._set_validation("Pronto para adicionar a caixa de texto.", "ready")
        else:
            self._set_validation("Digite o texto da caixa.", "neutral")

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)

    @Slot()
    def _render_page_preview(self) -> None:
        page_index = self.page_index
        page_size = self._document.pagePointSize(page_index).toSize()
        if page_size.isEmpty():
            return
        target = QSize(520, max(260, round(520 * page_size.height() / page_size.width())))
        image = self._document.render(page_index, target)
        self.placement_preview.set_pixmap(QPixmap.fromImage(image))
