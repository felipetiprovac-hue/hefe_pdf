from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QImage, QPixmap, QTransform
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.resources.icons import action_icon
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class TemporaryRotationDialog(QDialog):
    """Render one page for view-only rotation without touching the session."""

    def __init__(
        self,
        document: QPdfDocument,
        page_number: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        if not 0 <= page_number < document.pageCount():
            raise ValueError("A página escolhida não existe.")

        self._rotation = 0
        self._base_image = self._render_page(document, page_number)
        if self._base_image.isNull():
            raise ValueError("Não foi possível renderizar a página.")

        self.setObjectName("temporaryRotationDialog")
        self.setWindowTitle(f"Rotação temporária — página {page_number + 1}")
        self.setModal(True)
        self.setMinimumSize(640, 520)
        self.resize(820, 700)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 16)
        root.setSpacing(10)

        heading = QLabel("Rotação temporária da visualização", self)
        heading.setObjectName("dialogTitle")
        root.addWidget(heading)

        description = QLabel(
            "Esta rotação afeta somente esta visualização e não será salva no PDF.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        controls = QHBoxLayout()
        self.rotate_left_button = self._button(
            "Esquerda",
            "Girar a visualização 90° para a esquerda",
            "rotate-left",
        )
        self.reset_button = self._button(
            "Restaurar",
            "Restaurar a orientação original desta visualização",
            "pages",
        )
        self.rotate_right_button = self._button(
            "Direita",
            "Girar a visualização 90° para a direita",
            "rotate-right",
        )
        controls.addStretch(1)
        controls.addWidget(self.rotate_left_button)
        controls.addWidget(self.reset_button)
        controls.addWidget(self.rotate_right_button)
        controls.addStretch(1)
        root.addLayout(controls)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label = QLabel(self.scroll_area)
        self.preview_label.setObjectName("temporaryRotationPreview")
        self.preview_label.setAccessibleName("Prévia da página girada temporariamente")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll_area.setWidget(self.preview_label)
        root.addWidget(self.scroll_area, 1)

        self.rotation_label = QLabel(self)
        self.rotation_label.setAccessibleName("Rotação temporária atual")
        self.rotation_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.rotation_label)

        self.button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, self)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.rotate_left_button.clicked.connect(self.rotate_left)
        self.rotate_right_button.clicked.connect(self.rotate_right)
        self.reset_button.clicked.connect(self.reset_rotation)
        self.button_box.rejected.connect(self.reject)
        self._refresh_preview()

    @property
    def rotation(self) -> int:
        return self._rotation

    @Slot()
    def rotate_left(self) -> None:
        self._rotation = (self._rotation - 90) % 360
        self._refresh_preview()

    @Slot()
    def rotate_right(self) -> None:
        self._rotation = (self._rotation + 90) % 360
        self._refresh_preview()

    @Slot()
    def reset_rotation(self) -> None:
        self._rotation = 0
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        image = self._base_image
        if self._rotation:
            image = image.transformed(
                QTransform().rotate(self._rotation),
                Qt.TransformationMode.SmoothTransformation,
            )
        self.preview_label.setPixmap(QPixmap.fromImage(image))
        self.preview_label.resize(image.size())
        self.rotation_label.setText(f"Rotação temporária: {self._rotation}°")
        self.reset_button.setEnabled(self._rotation != 0)

    def _button(self, text: str, tooltip: str, icon_name: str) -> QPushButton:
        button = QPushButton(text, self)
        button.setObjectName("dialogSecondaryButton")
        button.setIcon(action_icon(icon_name))
        button.setToolTip(tooltip)
        button.setAccessibleDescription(tooltip)
        return button

    @staticmethod
    def _render_page(document: QPdfDocument, page_number: int) -> QImage:
        page_size = document.pagePointSize(page_number)
        if not page_size.isValid() or page_size.isEmpty():
            return QImage()
        longest_side = max(page_size.width(), page_size.height())
        scale = min(2.0, 1200 / longest_side)
        target = QSize(
            max(1, round(page_size.width() * scale)),
            max(1, round(page_size.height() * scale)),
        )
        return document.render(page_number, target)
