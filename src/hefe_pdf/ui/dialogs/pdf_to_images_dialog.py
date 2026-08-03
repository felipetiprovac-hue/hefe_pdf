from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap, QTransform
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.resources.icons import action_icon
from hefe_pdf.services.output_naming import build_output_stem
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class PdfToImagesDialog(QDialog):
    """Collect PDF pages, order, rotation, destination, and image format."""

    PAGE_ROLE = int(Qt.ItemDataRole.UserRole)
    ROTATION_ROLE = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_source: str | Path | None = None,
        initial_directory: str | Path | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("pdfToImagesDialog")
        self.setWindowTitle("PDF -> Imagens")
        self.setModal(True)
        self.setMinimumSize(560, 460)
        self.resize(620, 520)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        self._source_path: Path | None = None
        self._initial_directory = Path(initial_directory) if initial_directory else None
        self._page_labels: tuple[str, ...] = ()
        self._page_thumbnails: dict[int, QImage] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        title = QLabel("PDF -> Imagens", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            "Adicione um PDF de origem, reorganize a ordem e use as ferramentas de "
            "rotação antes de exportar as imagens. O PDF original não é alterado.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("dialogScroll")
        self.scroll_area.setAccessibleName("Configuracoes da exportacao para imagens")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget(self.scroll_area)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 5, 2)
        content_layout.setSpacing(10)

        source_card = QFrame(content)
        source_card.setObjectName("dialogCard")
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(12, 10, 12, 12)
        source_layout.setSpacing(7)

        source_title = QLabel("Arquivo de origem", source_card)
        source_title.setObjectName("dialogSectionTitle")
        source_layout.addWidget(source_title)

        source_row = QHBoxLayout()
        self.source_edit = QLabel("", source_card)
        self.source_edit.setObjectName("destinationField")
        self.source_edit.setAccessibleName("Arquivo de origem")
        self.source_edit.setMinimumHeight(34)
        self.source_edit.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.source_edit.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.source_edit.setWordWrap(False)
        source_title.setBuddy(self.source_edit)
        self.add_button = QPushButton("Adicionar PDF", source_card)
        self.add_button.setObjectName("dialogSecondaryButton")
        self.add_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
        )
        self.add_button.setToolTip("Escolher o PDF que será exportado para imagens")
        self.add_button.setAccessibleDescription(self.add_button.toolTip())
        self.remove_source_button = QPushButton("Remover", source_card)
        self.remove_source_button.setObjectName("dialogSecondaryButton")
        self.remove_source_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon)
        )
        self.remove_source_button.setToolTip("Remover o PDF selecionado da preparação")
        self.remove_source_button.setAccessibleDescription(self.remove_source_button.toolTip())
        source_row.addWidget(self.source_edit, 1)
        source_row.addWidget(self.add_button)
        source_row.addWidget(self.remove_source_button)
        source_layout.addLayout(source_row)
        content_layout.addWidget(source_card)

        pages_card = QFrame(content)
        pages_card.setObjectName("dialogCard")
        pages_layout = QVBoxLayout(pages_card)
        pages_layout.setContentsMargins(12, 10, 12, 12)
        pages_layout.setSpacing(7)

        pages_title = QLabel("Páginas na ordem de exportação", pages_card)
        pages_title.setObjectName("dialogSectionTitle")
        pages_layout.addWidget(pages_title)

        pages_hint = QLabel(
            "Arraste os itens, use os botões para mudar a ordem ou gire a página selecionada.",
            pages_card,
        )
        pages_hint.setObjectName("dialogHint")
        pages_layout.addWidget(pages_hint)

        self.page_list = QListWidget(pages_card)
        self.page_list.setObjectName("pdfPagesList")
        self.page_list.setAccessibleName("Páginas na ordem de exportação")
        self.page_list.setAccessibleDescription(
            "A ordem mostrada acima será usada ao exportar as imagens."
        )
        self.page_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.page_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.page_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.page_list.setIconSize(QSize(72, 52))
        self.page_list.setMinimumHeight(150)
        self.page_list.setMaximumHeight(170)
        pages_title.setBuddy(self.page_list)
        pages_layout.addWidget(self.page_list, 1)

        controls = QHBoxLayout()
        controls.setSpacing(7)
        self.remove_button = self._control_button(
            "Remover",
            "Remover a página selecionada da lista de exportação",
            QStyle.StandardPixmap.SP_TrashIcon,
            pages_card,
        )
        self.move_up_button = self._control_button(
            "Subir",
            "Mover a página selecionada uma posição para cima",
            QStyle.StandardPixmap.SP_ArrowUp,
            pages_card,
        )
        self.move_down_button = self._control_button(
            "Descer",
            "Mover a página selecionada uma posição para baixo",
            QStyle.StandardPixmap.SP_ArrowDown,
            pages_card,
        )
        self.rotate_left_button = self._control_button(
            "Esquerda",
            "Girar a página selecionada 90° para a esquerda",
            QStyle.StandardPixmap.SP_ArrowLeft,
            pages_card,
        )
        self.rotate_left_button.setIcon(action_icon("rotate-left"))
        self.rotate_right_button = self._control_button(
            "Direita",
            "Girar a página selecionada 90° para a direita",
            QStyle.StandardPixmap.SP_ArrowRight,
            pages_card,
        )
        self.rotate_right_button.setIcon(action_icon("rotate-right"))
        controls.addWidget(self.remove_button)
        controls.addWidget(self.move_up_button)
        controls.addWidget(self.move_down_button)
        controls.addStretch(1)
        controls.addWidget(self.rotate_left_button)
        controls.addWidget(self.rotate_right_button)
        pages_layout.addLayout(controls)
        content_layout.addWidget(pages_card)

        destination_card = QFrame(content)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(12, 10, 12, 12)
        destination_layout.setSpacing(7)

        destination_title = QLabel("Pasta de destino", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        destination_row = QHBoxLayout()
        self.destination_edit = QLabel("", destination_card)
        self.destination_edit.setObjectName("destinationField")
        self.destination_edit.setAccessibleName("Pasta de destino")
        self.destination_edit.setMinimumHeight(34)
        self.destination_edit.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.destination_edit.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.destination_edit.setWordWrap(False)
        destination_title.setBuddy(self.destination_edit)
        self.choose_destination_button = QPushButton("Escolher pasta", destination_card)
        self.choose_destination_button.setObjectName("dialogSecondaryButton")
        self.choose_destination_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogOpenButton)
        )
        self.choose_destination_button.setToolTip("Escolher a pasta onde as imagens serão salvas")
        self.choose_destination_button.setAccessibleDescription(
            self.choose_destination_button.toolTip()
        )
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.choose_destination_button)
        destination_layout.addLayout(destination_row)

        naming_row = QHBoxLayout()
        self.prefix_edit = QLineEdit(destination_card)
        self.prefix_edit.setAccessibleName("Prefixo das imagens")
        self.prefix_edit.setPlaceholderText("Prefixo opcional")
        self.prefix_edit.setMaxLength(41)
        self.suffix_edit = QLineEdit(destination_card)
        self.suffix_edit.setAccessibleName("Sufixo das imagens")
        self.suffix_edit.setPlaceholderText("Sufixo opcional")
        self.suffix_edit.setMaxLength(41)
        naming_row.addWidget(QLabel("Nomes:", destination_card))
        naming_row.addWidget(self.prefix_edit, 1)
        naming_row.addWidget(self.suffix_edit, 1)
        destination_layout.addLayout(naming_row)

        format_row = QHBoxLayout()
        format_label = QLabel("Formato de saída", destination_card)
        format_label.setObjectName("dialogSectionTitle")
        format_row.addWidget(format_label)
        format_row.addStretch(1)
        destination_layout.addLayout(format_row)

        format_buttons = QHBoxLayout()
        format_buttons.setSpacing(14)
        self.format_group = QButtonGroup(self)
        self.png_radio = QRadioButton("PNG", destination_card)
        self.png_radio.setChecked(True)
        self.jpeg_radio = QRadioButton("JPEG", destination_card)
        self.format_group.addButton(self.png_radio)
        self.format_group.addButton(self.jpeg_radio)
        format_buttons.addWidget(self.png_radio)
        format_buttons.addWidget(self.jpeg_radio)
        format_buttons.addStretch(1)
        destination_layout.addLayout(format_buttons)
        content_layout.addWidget(destination_card)
        content_layout.addStretch(1)
        self.scroll_area.setWidget(content)
        root.addWidget(self.scroll_area, 1)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da exportação")
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Exportar", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setAccessibleDescription(
            "Confirma a ordem das páginas e inicia a exportação"
        )
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box)

        self.add_button.clicked.connect(self.choose_source)
        self.remove_source_button.clicked.connect(self.remove_source)
        self.move_up_button.clicked.connect(self.move_selected_up)
        self.move_down_button.clicked.connect(self.move_selected_down)
        self.rotate_left_button.clicked.connect(self.rotate_selected_left)
        self.rotate_right_button.clicked.connect(self.rotate_selected_right)
        self.remove_button.clicked.connect(self.remove_selected)
        self.choose_destination_button.clicked.connect(self.choose_destination)
        self.prefix_edit.textChanged.connect(self._update_controls)
        self.suffix_edit.textChanged.connect(self._update_controls)
        self.page_list.currentRowChanged.connect(self._update_controls)
        self.page_list.model().rowsMoved.connect(lambda *_args: self._after_order_change())
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.source_edit, self.add_button)
        self.setTabOrder(self.add_button, self.remove_source_button)
        self.setTabOrder(self.remove_source_button, self.page_list)
        self.setTabOrder(self.page_list, self.remove_button)
        self.setTabOrder(self.remove_button, self.move_up_button)
        self.setTabOrder(self.move_up_button, self.move_down_button)
        self.setTabOrder(self.move_down_button, self.rotate_left_button)
        self.setTabOrder(self.rotate_left_button, self.rotate_right_button)
        self.setTabOrder(self.rotate_right_button, self.choose_destination_button)
        self.setTabOrder(self.choose_destination_button, self.prefix_edit)
        self.setTabOrder(self.prefix_edit, self.suffix_edit)
        self.setTabOrder(self.suffix_edit, self.png_radio)
        self.setTabOrder(self.png_radio, self.jpeg_radio)
        self.setTabOrder(self.jpeg_radio, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)

        if initial_source is not None:
            self._load_source(Path(initial_source))
        else:
            self._show_count_validation()
        self._update_controls()

    @property
    def ordered_pages(self) -> tuple[int, ...]:
        return tuple(
            int(self.page_list.item(row).data(self.PAGE_ROLE))
            for row in range(self.page_list.count())
        )

    @property
    def rotations(self) -> tuple[int, ...]:
        return tuple(
            int(self.page_list.item(row).data(self.ROTATION_ROLE))
            for row in range(self.page_list.count())
        )

    @property
    def destination_directory(self) -> Path | None:
        value = self.destination_edit.text().strip()
        return Path(value) if value else None

    @property
    def source_path(self) -> Path | None:
        return self._source_path

    @property
    def image_format(self) -> str:
        return "jpeg" if self.jpeg_radio.isChecked() else "png"

    @property
    def output_prefix(self) -> str:
        return self.prefix_edit.text().strip()

    @property
    def output_suffix(self) -> str:
        return self.suffix_edit.text().strip()

    @Slot()
    def choose_source(self) -> None:
        initial = (
            self._source_path.parent
            if self._source_path is not None
            else (self._initial_directory or Path.home() / "Documents")
        )
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Escolher PDF",
            str(initial if initial.is_dir() else Path.home()),
            "Documentos PDF (*.pdf)",
        )
        if not selected:
            return
        self._load_source(Path(selected))

    @Slot()
    def remove_source(self) -> None:
        self._source_path = None
        self._page_labels = ()
        self.source_edit.setText("")
        self.page_list.clear()
        self._show_count_validation()
        self._update_controls()

    def add_pages(self, page_count: int) -> None:
        self.page_list.clear()
        if page_count <= 0:
            self._set_validation("Adicione ao menos uma página.", "error")
            self._update_controls()
            return

        last_row = -1
        for index in range(page_count):
            label = self._page_labels[index] if index < len(self._page_labels) else str(index + 1)
            item = QListWidgetItem(self._page_thumbnail_icon(index), "")
            item.setData(self.PAGE_ROLE, index)
            item.setData(self.ROTATION_ROLE, 0)
            item.setToolTip(f"Página {index + 1}: {label}")
            item.setSizeHint(QSize(0, 56))
            self.page_list.addItem(item)
            last_row = self.page_list.count() - 1

        self._refresh_row_labels()
        if last_row >= 0:
            self.page_list.setCurrentRow(0)
        self._show_count_validation()
        self._update_controls()

    @Slot()
    def move_selected_up(self) -> None:
        self._move_selected(-1)

    @Slot()
    def move_selected_down(self) -> None:
        self._move_selected(1)

    @Slot()
    def rotate_selected_left(self) -> None:
        self._rotate_selected(-90)

    @Slot()
    def rotate_selected_right(self) -> None:
        self._rotate_selected(90)

    @Slot()
    def remove_selected(self) -> None:
        row = self.page_list.currentRow()
        if row < 0:
            return
        item = self.page_list.takeItem(row)
        del item
        if self.page_list.count():
            self.page_list.setCurrentRow(min(row, self.page_list.count() - 1))
        self._after_order_change()

    @Slot()
    def choose_destination(self) -> None:
        initial = self.destination_directory
        if initial is None:
            if self._initial_directory is not None:
                initial = self._initial_directory
            else:
                initial = Path.home() / "Documents"
        selected = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta para imagens",
            str(initial if initial.exists() else initial.parent),
        )
        if not selected:
            return
        self.destination_edit.setText(selected)
        self._update_controls()

    def accept(self) -> None:
        if self._source_path is None:
            self._set_validation("Adicione um PDF de origem.", "error")
            self.add_button.setFocus()
            return
        if not self.ordered_pages:
            self._set_validation("Selecione ao menos uma página.", "error")
            self.page_list.setFocus()
            return
        try:
            self._preview_output_stem()
        except ValueError as error:
            self._set_validation(str(error), "error")
            if "prefixo" in str(error).lower():
                self.prefix_edit.setFocus()
            else:
                self.suffix_edit.setFocus()
            return
        if self.destination_directory is None:
            self._set_validation("Escolha uma pasta de destino.", "error")
            self.choose_destination_button.setFocus()
            return
        super().accept()

    def _move_selected(self, offset: int) -> None:
        row = self.page_list.currentRow()
        target = row + offset
        if row < 0 or not 0 <= target < self.page_list.count():
            return
        item = self.page_list.takeItem(row)
        self.page_list.insertItem(target, item)
        self.page_list.setCurrentRow(target)
        self._after_order_change()

    def _rotate_selected(self, degrees: int) -> None:
        row = self.page_list.currentRow()
        if row < 0:
            return
        item = self.page_list.item(row)
        if item is None:
            return
        rotation = (int(item.data(self.ROTATION_ROLE)) + degrees) % 360
        item.setData(self.ROTATION_ROLE, rotation)
        page_number = int(item.data(self.PAGE_ROLE))
        item.setIcon(self._page_thumbnail_icon(page_number, rotation=rotation))
        self._refresh_row_labels()
        self._update_controls()

    def _load_source(self, path: Path) -> None:
        if path.suffix.lower() != ".pdf" or not path.is_file():
            self._set_validation("Escolha um arquivo PDF válido.", "error")
            return

        document = QPdfDocument(self)
        load_error = document.load(str(path))
        if not self._qt_error_is_none(load_error) or document.status() != QPdfDocument.Status.Ready:
            self._set_validation("Não foi possível abrir o PDF selecionado.", "error")
            return

        page_count = document.pageCount()
        page_labels = [
            str(document.pageLabel(page)).strip() or str(page + 1) for page in range(page_count)
        ]
        self._source_path = path
        self._page_labels = tuple(page_labels)
        self._page_thumbnails = {
            page: self._render_page(document, page) for page in range(page_count)
        }
        self.source_edit.setText(str(path))
        self.add_pages(page_count)
        self._show_count_validation()
        self._update_controls()

    def _after_order_change(self) -> None:
        self._refresh_row_labels()
        self._update_controls()
        self._show_count_validation()

    def _refresh_row_labels(self) -> None:
        for row in range(self.page_list.count()):
            item = self.page_list.item(row)
            page_number = int(item.data(self.PAGE_ROLE))
            rotation = int(item.data(self.ROTATION_ROLE))
            label = self._page_labels[page_number] if page_number < len(self._page_labels) else ""
            rotation_text = "0°" if rotation == 0 else f"{rotation}°"
            label_text = f"  —  {label}" if label and label != str(page_number + 1) else ""
            item.setText(f"{row + 1:02d}  Página {page_number + 1}{label_text}  —  {rotation_text}")

    @Slot()
    def _update_controls(self) -> None:
        row = self.page_list.currentRow()
        count = self.page_list.count()
        has_selection = 0 <= row < count
        try:
            self._preview_output_stem()
            naming_valid = True
        except ValueError:
            naming_valid = False
        self.remove_button.setEnabled(has_selection)
        self.move_up_button.setEnabled(row > 0)
        self.move_down_button.setEnabled(0 <= row < count - 1)
        self.rotate_left_button.setEnabled(has_selection)
        self.rotate_right_button.setEnabled(has_selection)
        self.accept_button.setEnabled(
            count >= 1 and self.destination_directory is not None and naming_valid
        )
        if (
            naming_valid
            or not self.validation_label.text()
            or self.validation_label.property("state") != "error"
        ):
            self._show_count_validation()

    def _show_count_validation(self) -> None:
        count = self.page_list.count()
        if count == 0:
            if self._source_path is None:
                self._set_validation("Adicione um PDF de origem.", "neutral")
            else:
                self._set_validation("Adicione ou selecione páginas para exportar.", "neutral")
            return
        try:
            preview_stem = self._preview_output_stem()
        except ValueError as error:
            self._set_validation(str(error), "error")
            return
        message = f"{count} páginas prontas para exportação."
        destination = self.destination_directory
        if destination is None:
            message += " Escolha a pasta de destino para continuar."
            self._set_validation(message, "neutral")
        else:
            extension = "jpg" if self.image_format == "jpeg" else "png"
            message += (
                f" Saída em {self.image_format.upper()}. Exemplo: {preview_stem}_p001.{extension}."
            )
            self._set_validation(message, "ready")

    def _preview_output_stem(self) -> str:
        base_stem = self._source_path.stem if self._source_path is not None else "documento"
        return build_output_stem(
            base_stem,
            prefix=self.output_prefix,
            suffix=self.output_suffix,
        )

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setAccessibleDescription(message)
        self.validation_label.setProperty("state", state)
        style = self.validation_label.style()
        style.unpolish(self.validation_label)
        style.polish(self.validation_label)

    @staticmethod
    def _qt_error_is_none(error: object) -> bool:
        name = getattr(error, "name", str(error).rsplit(".", 1)[-1])
        return name in {"None_", "None", "NoError"}

    def _page_thumbnail_icon(self, page_number: int, *, rotation: int = 0) -> QIcon:
        base = self._page_thumbnails.get(page_number, QImage())
        if base.isNull():
            return action_icon("pages")
        if rotation:
            base = base.transformed(QTransform().rotate(rotation))

        target_size = QSize(72, 52)
        pixmap = QPixmap.fromImage(base).scaled(
            target_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        canvas = QPixmap(target_size)
        canvas.fill(QColor("#FFFFFF"))
        painter = QPainter(canvas)
        x = (canvas.width() - pixmap.width()) // 2
        y = (canvas.height() - pixmap.height()) // 2
        painter.drawPixmap(x, y, pixmap)
        painter.setPen(QPen(QColor("#D2D8E6"), 1))
        painter.drawRect(canvas.rect().adjusted(0, 0, -1, -1))
        painter.end()
        return QIcon(canvas)

    def _render_page(self, document: QPdfDocument, page_number: int) -> QImage:
        point_size = document.pagePointSize(page_number)
        if point_size.isEmpty():
            return QImage()
        target_size = QSize(
            max(1, round(point_size.width() * 72 / 72.0)),
            max(1, round(point_size.height() * 72 / 72.0)),
        )
        return document.render(page_number, target_size)

    def _control_button(
        self,
        text: str,
        tooltip: str,
        icon: QStyle.StandardPixmap,
        parent: QWidget,
    ) -> QPushButton:
        button = QPushButton(text, parent)
        button.setObjectName("dialogSecondaryButton")
        button.setIcon(self.style().standardIcon(icon))
        button.setToolTip(tooltip)
        button.setAccessibleDescription(tooltip)
        return button
