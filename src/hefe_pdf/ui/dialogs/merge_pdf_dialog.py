from __future__ import annotations

import os
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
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


class MergePdfDialog(QDialog):
    """Collect two or more local PDFs and expose them in the chosen order."""

    PATH_ROLE = int(Qt.ItemDataRole.UserRole)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_paths: Iterable[str | Path] = (),
    ) -> None:
        super().__init__(parent)
        self.setObjectName("mergePdfDialog")
        self.setWindowTitle("Juntar PDFs")
        self.setModal(True)
        self.setMinimumSize(620, 460)
        self.resize(720, 560)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        title = QLabel("Juntar PDFs", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            "Escolha pelo menos dois arquivos e organize a ordem do PDF final. "
            "Os documentos originais permanecem inalterados.",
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

        list_label = QLabel("Arquivos na ordem de junção", card)
        list_label.setObjectName("dialogSectionTitle")
        card_layout.addWidget(list_label)

        list_hint = QLabel(
            "Arraste os itens ou use os botões para alterar a ordem.",
            card,
        )
        list_hint.setObjectName("dialogHint")
        card_layout.addWidget(list_hint)

        self.file_list = QListWidget(card)
        self.file_list.setObjectName("mergeFileList")
        self.file_list.setAccessibleName("Arquivos na ordem de junção")
        self.file_list.setAccessibleDescription(
            "A ordem de cima para baixo será usada no PDF unido."
        )
        self.file_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.file_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.file_list.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.file_list.setMinimumHeight(100)
        list_label.setBuddy(self.file_list)
        card_layout.addWidget(self.file_list, 1)

        controls = QHBoxLayout()
        controls.setSpacing(7)
        self.add_button = self._control_button(
            "Adicionar PDFs",
            "Escolher um ou mais arquivos PDF para incluir",
            QStyle.StandardPixmap.SP_DialogOpenButton,
            card,
        )
        self.remove_button = self._control_button(
            "Remover",
            "Remover o arquivo selecionado da lista",
            QStyle.StandardPixmap.SP_TrashIcon,
            card,
        )
        self.move_up_button = self._control_button(
            "Subir",
            "Mover o arquivo selecionado uma posição para cima",
            QStyle.StandardPixmap.SP_ArrowUp,
            card,
        )
        self.move_down_button = self._control_button(
            "Descer",
            "Mover o arquivo selecionado uma posição para baixo",
            QStyle.StandardPixmap.SP_ArrowDown,
            card,
        )
        self.sort_ascending_button = self._control_button(
            "A–Z",
            "Ordenar os arquivos pelo nome, de A a Z",
            QStyle.StandardPixmap.SP_ArrowUp,
            card,
        )
        self.sort_descending_button = self._control_button(
            "Z–A",
            "Ordenar os arquivos pelo nome, de Z a A",
            QStyle.StandardPixmap.SP_ArrowDown,
            card,
        )
        controls.addWidget(self.add_button)
        controls.addWidget(self.remove_button)
        controls.addStretch(1)
        controls.addWidget(self.sort_ascending_button)
        controls.addWidget(self.sort_descending_button)
        controls.addWidget(self.move_up_button)
        controls.addWidget(self.move_down_button)
        card_layout.addLayout(controls)

        separator_help = "Insere uma página em branco entre cada documento."
        self.separator_checkbox = QCheckBox("Inserir página separadora em branco", card)
        self.separator_checkbox.setToolTip(separator_help)
        self.separator_checkbox.setAccessibleDescription(separator_help)
        card_layout.addWidget(self.separator_checkbox)
        root.addWidget(card, 1)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da seleção de arquivos")
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Juntar PDFs", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setAccessibleDescription(
            "Confirma a ordem e continua para a criação do PDF unido"
        )
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box)

        self.add_button.clicked.connect(self.choose_files)
        self.remove_button.clicked.connect(self.remove_selected)
        self.move_up_button.clicked.connect(self.move_selected_up)
        self.move_down_button.clicked.connect(self.move_selected_down)
        self.sort_ascending_button.clicked.connect(self.sort_ascending)
        self.sort_descending_button.clicked.connect(self.sort_descending)
        self.file_list.currentRowChanged.connect(self._update_controls)
        self.file_list.model().rowsMoved.connect(lambda *_args: self._after_order_change())
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.add_button, self.file_list)
        self.setTabOrder(self.file_list, self.remove_button)
        self.setTabOrder(self.remove_button, self.move_up_button)
        self.setTabOrder(self.move_up_button, self.move_down_button)
        self.setTabOrder(self.move_down_button, self.sort_ascending_button)
        self.setTabOrder(self.sort_ascending_button, self.sort_descending_button)
        self.setTabOrder(self.sort_descending_button, self.separator_checkbox)
        self.setTabOrder(self.separator_checkbox, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)

        self.add_paths(initial_paths)
        self._update_controls()

    @property
    def paths(self) -> tuple[Path, ...]:
        """Return the files in their visual top-to-bottom order."""

        return tuple(
            Path(str(self.file_list.item(row).data(self.PATH_ROLE)))
            for row in range(self.file_list.count())
        )

    @property
    def ordered_paths(self) -> tuple[Path, ...]:
        """Compatibility alias that makes the ordering explicit to callers."""

        return self.paths

    @property
    def insert_separator_pages(self) -> bool:
        """Return whether one blank page should separate adjacent PDFs."""

        return self.separator_checkbox.isChecked()

    @Slot()
    def choose_files(self) -> None:
        initial_directory = self.paths[0].parent if self.paths else Path.home() / "Documents"
        if not initial_directory.is_dir():
            initial_directory = Path.home()
        selected, _ = QFileDialog.getOpenFileNames(
            self,
            "Adicionar PDFs",
            str(initial_directory),
            "Documentos PDF (*.pdf)",
        )
        if selected:
            self.add_paths(selected)

    def add_paths(self, paths: Iterable[str | Path]) -> None:
        """Append existing PDF files, ignoring duplicates and unsupported items."""

        existing = {self._path_key(path) for path in self.paths}
        added = 0
        duplicates = 0
        invalid = 0
        last_row = -1
        for value in paths:
            path = Path(value)
            if path.suffix.lower() != ".pdf" or not path.is_file():
                invalid += 1
                continue
            key = self._path_key(path)
            if key in existing:
                duplicates += 1
                continue

            item = QListWidgetItem(action_icon("pages"), "")
            item.setData(self.PATH_ROLE, str(path))
            item.setToolTip(str(path))
            item.setSizeHint(QSize(0, 40))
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
                "1 item não era um PDF local válido"
                if invalid == 1
                else f"{invalid} itens não eram PDFs locais válidos"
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
    def sort_ascending(self) -> None:
        self._sort_paths(reverse=False)

    @Slot()
    def sort_descending(self) -> None:
        self._sort_paths(reverse=True)

    def accept(self) -> None:
        if len(self.paths) < 2:
            self._set_validation("Adicione pelo menos dois arquivos PDF.", "error")
            (self.file_list if self.file_list.count() else self.add_button).setFocus()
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

    def _sort_paths(self, *, reverse: bool) -> None:
        if self.file_list.count() < 2:
            return

        selected_item = self.file_list.currentItem()
        selected_key = (
            self._path_key(Path(str(selected_item.data(self.PATH_ROLE))))
            if selected_item is not None
            else None
        )
        items: list[QListWidgetItem] = []
        while self.file_list.count():
            item = self.file_list.takeItem(0)
            if item is not None:
                items.append(item)

        items.sort(
            key=lambda item: self._sort_key(Path(str(item.data(self.PATH_ROLE)))),
            reverse=reverse,
        )
        for row, item in enumerate(items):
            self.file_list.addItem(item)
            if selected_key == self._path_key(Path(str(item.data(self.PATH_ROLE)))):
                self.file_list.setCurrentRow(row)
        self._after_order_change()

    def _after_order_change(self) -> None:
        self._refresh_row_labels()
        self._update_controls()
        self._show_count_validation()

    def _refresh_row_labels(self) -> None:
        for row in range(self.file_list.count()):
            item = self.file_list.item(row)
            path = Path(str(item.data(self.PATH_ROLE)))
            parent_label = path.parent.name or str(path.parent)
            item.setText(f"{row + 1:02d}  {path.name}  —  {parent_label}")

    @Slot()
    def _update_controls(self) -> None:
        row = self.file_list.currentRow()
        count = self.file_list.count()
        self.remove_button.setEnabled(row >= 0)
        self.move_up_button.setEnabled(row > 0)
        self.move_down_button.setEnabled(0 <= row < count - 1)
        self.sort_ascending_button.setEnabled(count >= 2)
        self.sort_descending_button.setEnabled(count >= 2)
        self.accept_button.setEnabled(count >= 2)
        if not self.validation_label.text() or self.validation_label.property("state") != "error":
            self._show_count_validation()

    def _show_count_validation(self) -> None:
        count = self.file_list.count()
        if count == 0:
            self._set_validation("Adicione pelo menos dois arquivos PDF.", "neutral")
        elif count == 1:
            self._set_validation("Adicione mais um PDF para continuar.", "neutral")
        else:
            self._set_validation(f"{count} arquivos prontos, na ordem mostrada acima.", "ready")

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

    @classmethod
    def _sort_key(cls, path: Path) -> tuple[str, str, str]:
        decomposed_name = unicodedata.normalize("NFKD", path.name)
        accentless_name = "".join(
            character for character in decomposed_name if not unicodedata.combining(character)
        )
        return accentless_name.casefold(), path.name.casefold(), cls._path_key(path)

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
