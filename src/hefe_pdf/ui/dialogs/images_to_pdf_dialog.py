from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QColor, QIcon, QImageReader, QPainter, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.resources.icons import action_icon
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class ImagesToPdfDialog(QDialog):
    """Collect local images, their order, and per-image rotation before conversion."""

    PATH_ROLE = int(Qt.ItemDataRole.UserRole)
    ROTATION_ROLE = int(Qt.ItemDataRole.UserRole) + 1

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_paths: Iterable[str | Path] = (),
    ) -> None:
        super().__init__(parent)
        self.setObjectName("imagesToPdfDialog")
        self.setWindowTitle("Imagens -> PDF")
        self.setModal(True)
        self.setMinimumSize(660, 500)
        self.resize(760, 620)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        title = QLabel("Imagens -> PDF", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            "Escolha as imagens, reorganize a ordem e use as ferramentas de rotação antes de "
            "gerar o PDF final. Os arquivos originais permanecem intactos.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        card = QFrame(self)
        card.setObjectName("dialogCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 14, 16, 16)
        card_layout.setSpacing(10)

        list_label = QLabel("Imagens na ordem de conversão", card)
        list_label.setObjectName("dialogSectionTitle")
        card_layout.addWidget(list_label)

        list_hint = QLabel(
            "Arraste os itens, use os botões para mudar a ordem ou rode a imagem selecionada.",
            card,
        )
        list_hint.setObjectName("dialogHint")
        card_layout.addWidget(list_hint)

        self.file_list = QListWidget(card)
        self.file_list.setObjectName("imagesFileList")
        self.file_list.setAccessibleName("Imagens na ordem de conversão")
        self.file_list.setAccessibleDescription(
            "A ordem de cima para baixo será usada ao gerar o PDF."
        )
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.file_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.file_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.file_list.setIconSize(QSize(72, 52))
        self.file_list.setMinimumHeight(180)
        list_label.setBuddy(self.file_list)
        card_layout.addWidget(self.file_list, 1)

        controls = QHBoxLayout()
        controls.setSpacing(7)
        self.add_button = self._control_button(
            "Adicionar imagens",
            "Escolher um ou mais arquivos de imagem para converter",
            QStyle.StandardPixmap.SP_DialogOpenButton,
            card,
        )
        self.remove_button = self._control_button(
            "Remover",
            "Remover a imagem selecionada da lista",
            QStyle.StandardPixmap.SP_TrashIcon,
            card,
        )
        self.move_up_button = self._control_button(
            "Subir",
            "Mover a imagem selecionada uma posição para cima",
            QStyle.StandardPixmap.SP_ArrowUp,
            card,
        )
        self.move_down_button = self._control_button(
            "Descer",
            "Mover a imagem selecionada uma posição para baixo",
            QStyle.StandardPixmap.SP_ArrowDown,
            card,
        )
        self.rotate_left_button = self._control_button(
            "Esquerda",
            "Girar a imagem selecionada 90° para a esquerda",
            QStyle.StandardPixmap.SP_ArrowLeft,
            card,
        )
        self.rotate_left_button.setIcon(action_icon("rotate-left"))
        self.rotate_right_button = self._control_button(
            "Direita",
            "Girar a imagem selecionada 90° para a direita",
            QStyle.StandardPixmap.SP_ArrowRight,
            card,
        )
        self.rotate_right_button.setIcon(action_icon("rotate-right"))
        controls.addWidget(self.add_button)
        controls.addWidget(self.remove_button)
        controls.addStretch(1)
        controls.addWidget(self.move_up_button)
        controls.addWidget(self.move_down_button)
        controls.addWidget(self.rotate_left_button)
        controls.addWidget(self.rotate_right_button)
        card_layout.addLayout(controls)
        root.addWidget(card, 1)

        destination_card = QFrame(self)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(9)

        destination_title = QLabel("Arquivo de destino", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        destination_row = QHBoxLayout()
        self.destination_edit = QLabel("", destination_card)
        self.destination_edit.setObjectName("destinationField")
        self.destination_edit.setAccessibleName("Arquivo de destino")
        self.destination_edit.setMinimumHeight(34)
        self.destination_edit.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.destination_edit.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.destination_edit.setWordWrap(False)
        destination_title.setBuddy(self.destination_edit)
        self.choose_destination_button = QPushButton("Escolher arquivo", destination_card)
        self.choose_destination_button.setObjectName("dialogSecondaryButton")
        self.choose_destination_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        )
        self.choose_destination_button.setToolTip("Escolher onde salvar o PDF convertido")
        self.choose_destination_button.setAccessibleDescription(
            self.choose_destination_button.toolTip()
        )
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.choose_destination_button)
        destination_layout.addLayout(destination_row)
        root.addWidget(destination_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da conversão")
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Converter", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setAccessibleDescription(
            "Confirma a ordem e continua para criar o PDF convertido"
        )
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box)

        self.add_button.clicked.connect(self.choose_files)
        self.remove_button.clicked.connect(self.remove_selected)
        self.move_up_button.clicked.connect(self.move_selected_up)
        self.move_down_button.clicked.connect(self.move_selected_down)
        self.rotate_left_button.clicked.connect(self.rotate_selected_left)
        self.rotate_right_button.clicked.connect(self.rotate_selected_right)
        self.choose_destination_button.clicked.connect(self.choose_destination)
        self.file_list.currentRowChanged.connect(self._update_controls)
        self.file_list.model().rowsMoved.connect(lambda *_args: self._after_order_change())
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.add_button, self.file_list)
        self.setTabOrder(self.file_list, self.remove_button)
        self.setTabOrder(self.remove_button, self.move_up_button)
        self.setTabOrder(self.move_up_button, self.move_down_button)
        self.setTabOrder(self.move_down_button, self.rotate_left_button)
        self.setTabOrder(self.rotate_left_button, self.rotate_right_button)
        self.setTabOrder(self.rotate_right_button, self.choose_destination_button)
        self.setTabOrder(self.choose_destination_button, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)

        self.add_paths(initial_paths)
        self._update_controls()

    @property
    def ordered_paths(self) -> tuple[Path, ...]:
        return tuple(
            Path(str(self.file_list.item(row).data(self.PATH_ROLE)))
            for row in range(self.file_list.count())
        )

    @property
    def rotations(self) -> tuple[int, ...]:
        return tuple(
            int(self.file_list.item(row).data(self.ROTATION_ROLE))
            for row in range(self.file_list.count())
        )

    @property
    def destination(self) -> Path | None:
        value = self.destination_edit.text().strip()
        return Path(value) if value else None

    @Slot()
    def choose_files(self) -> None:
        initial_directory = self.ordered_paths[0].parent if self.ordered_paths else Path.home()
        selected, _ = QFileDialog.getOpenFileNames(
            self,
            "Adicionar imagens",
            str(initial_directory if initial_directory.is_dir() else Path.home()),
            "Imagens (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp)",
        )
        if selected:
            self.add_paths(selected)

    @Slot()
    def choose_destination(self) -> None:
        initial = self.destination or (
            self.ordered_paths[0].with_name(f"{self.ordered_paths[0].stem}.pdf")
            if self.ordered_paths
            else Path.home() / "Documents" / "imagens_convertidas.pdf"
        )
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF convertido",
            str(initial),
            "Documentos PDF (*.pdf)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return
        destination = Path(selected)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        self.destination_edit.setText(str(destination))
        self._update_controls()

    def add_paths(self, paths: Iterable[str | Path]) -> None:
        existing = {self._path_key(path) for path in self.ordered_paths}
        added = 0
        duplicates = 0
        invalid = 0
        last_row = -1
        supported_suffixes = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
        for value in paths:
            path = Path(value)
            if path.suffix.lower() not in supported_suffixes:
                invalid += 1
                continue
            if not path.is_file():
                invalid += 1
                continue
            key = self._path_key(path)
            if key in existing:
                duplicates += 1
                continue

            item = QListWidgetItem(self._thumbnail_icon(path), "")
            item.setData(self.PATH_ROLE, str(path))
            item.setData(self.ROTATION_ROLE, 0)
            item.setToolTip(str(path))
            item.setSizeHint(QSize(0, 56))
            self.file_list.addItem(item)
            existing.add(key)
            added += 1
            last_row = self.file_list.count() - 1

        self._refresh_row_labels()
        if last_row >= 0:
            self.file_list.setCurrentRow(last_row)
        self._update_controls()

        notices: list[str] = []
        if duplicates:
            notices.append(
                "1 arquivo já estava na lista"
                if duplicates == 1
                else f"{duplicates} arquivos já estavam na lista"
            )
        if invalid:
            notices.append(
                "1 item não era uma imagem local válida"
                if invalid == 1
                else f"{invalid} itens não eram imagens locais válidas"
            )
        if notices:
            self._set_validation("; ".join(notices) + ".", "error")
        elif added:
            self._show_count_validation()

    @Slot()
    def remove_selected(self) -> None:
        row = self.file_list.currentRow()
        if row < 0:
            return
        item = self.file_list.takeItem(row)
        del item
        if self.file_list.count():
            self.file_list.setCurrentRow(min(row, self.file_list.count() - 1))
        self._after_order_change()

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

    def accept(self) -> None:
        if not self.ordered_paths:
            self._set_validation("Adicione pelo menos uma imagem.", "error")
            (self.file_list if self.file_list.count() else self.add_button).setFocus()
            return
        if self.destination is None:
            self._set_validation("Escolha onde salvar o PDF convertido.", "error")
            self.choose_destination_button.setFocus()
            return
        super().accept()

    def _move_selected(self, offset: int) -> None:
        row = self.file_list.currentRow()
        target = row + offset
        if row < 0 or not 0 <= target < self.file_list.count():
            return
        item = self.file_list.takeItem(row)
        self.file_list.insertItem(target, item)
        self.file_list.setCurrentRow(target)
        self._after_order_change()

    def _rotate_selected(self, degrees: int) -> None:
        row = self.file_list.currentRow()
        if row < 0:
            return
        item = self.file_list.item(row)
        if item is None:
            return
        rotation = (int(item.data(self.ROTATION_ROLE)) + degrees) % 360
        item.setData(self.ROTATION_ROLE, rotation)
        self._refresh_row_labels()
        self._update_controls()

    def _after_order_change(self) -> None:
        self._refresh_row_labels()
        self._update_controls()
        self._show_count_validation()

    def _refresh_row_labels(self) -> None:
        for row in range(self.file_list.count()):
            item = self.file_list.item(row)
            path = Path(str(item.data(self.PATH_ROLE)))
            rotation = int(item.data(self.ROTATION_ROLE))
            rotation_text = "0 graus" if rotation == 0 else f"{rotation} graus"
            parent_label = path.parent.name or str(path.parent)
            item.setText(f"{row + 1:02d}  {path.name}  -  {rotation_text}  -  {parent_label}")
            item.setIcon(self._thumbnail_icon(path, rotation=rotation))

    @Slot()
    def _update_controls(self) -> None:
        row = self.file_list.currentRow()
        count = self.file_list.count()
        has_selection = 0 <= row < count
        self.remove_button.setEnabled(has_selection)
        self.move_up_button.setEnabled(row > 0)
        self.move_down_button.setEnabled(0 <= row < count - 1)
        self.rotate_left_button.setEnabled(has_selection)
        self.rotate_right_button.setEnabled(has_selection)
        self.accept_button.setEnabled(count >= 1 and self.destination is not None)
        if not self.validation_label.text() or self.validation_label.property("state") != "error":
            self._show_count_validation()

    def _show_count_validation(self) -> None:
        count = self.file_list.count()
        if count == 0:
            self._set_validation("Adicione pelo menos uma imagem.", "neutral")
        else:
            message = f"{count} imagens prontas, na ordem mostrada acima."
            if self.destination is None:
                message += " Escolha o arquivo de saída para continuar."
                self._set_validation(message, "neutral")
            else:
                self._set_validation(message, "ready")

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setAccessibleDescription(message)
        self.validation_label.setProperty("state", state)
        style = self.validation_label.style()
        style.unpolish(self.validation_label)
        style.polish(self.validation_label)

    @staticmethod
    def _path_key(path: Path) -> str:
        return os.path.normcase(os.path.abspath(path))

    @staticmethod
    def _thumbnail_icon(path: Path, *, rotation: int = 0) -> QIcon:
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            return action_icon("pages")
        if rotation:
            image = image.transformed(QTransform().rotate(rotation))

        target_size = QSize(72, 52)
        pixmap = QPixmap.fromImage(image).scaled(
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
