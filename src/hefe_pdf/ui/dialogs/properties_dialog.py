from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class PropertiesDialog(QDialog):
    """Show technical properties and edit standard PDF metadata."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        source_name: str,
        page_count: int,
        file_size: int,
        pdf_version: str,
        creator: str,
        producer: str,
        title: str,
        author: str,
        subject: str,
        keywords: str,
        initial_destination: str | Path,
    ) -> None:
        super().__init__(parent)
        self._destination = Path(initial_destination)
        self._initial_values = (title, author, subject, keywords)

        self.setObjectName("propertiesDialog")
        self.setWindowTitle("Propriedades e metadados")
        self.setModal(True)
        self.setMinimumSize(600, 580)
        self.resize(680, 640)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        heading = QLabel("Propriedades e metadados", self)
        heading.setObjectName("dialogTitle")
        root.addWidget(heading)

        description = QLabel(
            "Consulte as propriedades, edite os metadados e escolha se deseja "
            "continuar editando ou salvar o resultado.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        properties_card = QFrame(self)
        properties_card.setObjectName("dialogCard")
        properties_layout = QFormLayout(properties_card)
        properties_layout.setContentsMargins(16, 14, 16, 16)
        properties_layout.setHorizontalSpacing(18)
        properties_layout.setVerticalSpacing(8)
        properties_layout.addRow("Arquivo:", QLabel(source_name, properties_card))
        properties_layout.addRow("Páginas:", QLabel(str(page_count), properties_card))
        properties_layout.addRow(
            "Tamanho:",
            QLabel(self._format_size(file_size), properties_card),
        )
        properties_layout.addRow(
            "Versão PDF:",
            QLabel(pdf_version or "Não informada", properties_card),
        )
        properties_layout.addRow(
            "Criador:",
            QLabel(creator or "Não informado", properties_card),
        )
        properties_layout.addRow(
            "Produtor:",
            QLabel(producer or "Não informado", properties_card),
        )
        root.addWidget(properties_card)

        metadata_card = QFrame(self)
        metadata_card.setObjectName("dialogCard")
        metadata_layout = QFormLayout(metadata_card)
        metadata_layout.setContentsMargins(16, 14, 16, 16)
        metadata_layout.setHorizontalSpacing(18)
        metadata_layout.setVerticalSpacing(9)
        self.title_edit = self._metadata_edit("Título", title, metadata_card)
        self.author_edit = self._metadata_edit("Autor", author, metadata_card)
        self.subject_edit = self._metadata_edit("Assunto", subject, metadata_card)
        self.keywords_edit = self._metadata_edit(
            "Palavras-chave",
            keywords,
            metadata_card,
        )
        metadata_layout.addRow("Título:", self.title_edit)
        metadata_layout.addRow("Autor:", self.author_edit)
        metadata_layout.addRow("Assunto:", self.subject_edit)
        metadata_layout.addRow("Palavras-chave:", self.keywords_edit)
        root.addWidget(metadata_card)

        destination_card = QFrame(self)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(8)
        destination_title = QLabel("Depois de aplicar", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)
        self.result_mode_combo = QComboBox(destination_card)
        self.result_mode_combo.setAccessibleName("Destino dos metadados")
        self.result_mode_combo.addItem("Continuar editando", "continue")
        self.result_mode_combo.addItem("Salvar como novo arquivo", "save")
        destination_layout.addWidget(self.result_mode_combo)
        destination_row = QHBoxLayout()
        self.destination_edit = QLineEdit(str(self._destination), destination_card)
        self.destination_edit.setObjectName("destinationField")
        self.destination_edit.setAccessibleName("Arquivo de destino")
        self.destination_edit.setReadOnly(True)
        self.browse_button = QPushButton("Escolher arquivo", destination_card)
        self.browse_button.setObjectName("dialogSecondaryButton")
        self.browse_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        )
        self.browse_button.setToolTip("Escolher onde salvar a cópia com metadados")
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        root.addWidget(destination_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da edição de metadados")
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        self.button_box = QDialogButtonBox(self)
        self.close_button = self.button_box.addButton(
            "Fechar",
            QDialogButtonBox.ButtonRole.RejectRole,
        )
        self.accept_button = self.button_box.addButton(
            "Aplicar alterações",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.browse_button.clicked.connect(self.choose_destination)
        self.result_mode_combo.currentIndexChanged.connect(self._update_controls)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        for edit in self._metadata_edits:
            edit.textChanged.connect(self._update_controls)
        self._update_controls()

    @property
    def destination(self) -> Path:
        return self._destination

    @property
    def continue_editing(self) -> bool:
        return self.result_mode_combo.currentData() == "continue"

    @property
    def title(self) -> str:
        return self.title_edit.text().strip()

    @property
    def author(self) -> str:
        return self.author_edit.text().strip()

    @property
    def subject(self) -> str:
        return self.subject_edit.text().strip()

    @property
    def keywords(self) -> str:
        return self.keywords_edit.text().strip()

    @property
    def _metadata_edits(self) -> tuple[QLineEdit, ...]:
        return (
            self.title_edit,
            self.author_edit,
            self.subject_edit,
            self.keywords_edit,
        )

    @Slot()
    def choose_destination(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF com metadados",
            str(self._destination),
            "Documentos PDF (*.pdf)",
            options=QFileDialog.Option.DontConfirmOverwrite,
        )
        if not selected:
            return
        destination = Path(selected)
        if destination.suffix.lower() != ".pdf":
            destination = destination.with_suffix(".pdf")
        self._destination = destination
        self.destination_edit.setText(str(destination))
        self._update_controls()

    def accept(self) -> None:
        self._update_controls()
        if self.accept_button.isEnabled():
            super().accept()

    @Slot()
    def _update_controls(self) -> None:
        current = (self.title, self.author, self.subject, self.keywords)
        changed = current != self._initial_values
        self.destination_edit.setEnabled(not self.continue_editing)
        self.browse_button.setEnabled(not self.continue_editing)
        self.accept_button.setEnabled(changed)
        if changed:
            action = (
                "continuar editando"
                if self.continue_editing
                else "salvar o resultado em uma nova cópia"
            )
            self._set_validation(
                f"Alterações prontas para {action}; o original será preservado.",
                "ready",
            )
        else:
            self._set_validation(
                "Altere pelo menos um campo para aplicar os novos metadados.",
                "neutral",
            )

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setAccessibleDescription(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)

    @staticmethod
    def _metadata_edit(name: str, value: str, parent: QWidget) -> QLineEdit:
        edit = QLineEdit(value, parent)
        edit.setAccessibleName(name)
        edit.setMaxLength(500)
        return edit

    @staticmethod
    def _format_size(size: int) -> str:
        value = max(0, int(size))
        if value < 1024:
            return f"{value} bytes"
        if value < 1024 * 1024:
            return f"{value / 1024:.1f} KB"
        return f"{value / (1024 * 1024):.1f} MB"
