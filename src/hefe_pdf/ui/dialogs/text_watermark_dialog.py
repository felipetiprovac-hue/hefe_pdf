from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.models.watermark_config import TextWatermarkConfig
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class TextWatermarkDialog(QDialog):
    """Collect watermark text and choose whether editing should continue."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        source_name: str,
        initial_destination: str | Path,
        config: TextWatermarkConfig | None = None,
    ) -> None:
        super().__init__(parent)
        self._destination = Path(initial_destination)
        self._remove_requested = False

        self.setObjectName("textWatermarkDialog")
        self.setWindowTitle("Marca d'agua")
        self.setModal(True)
        self.setMinimumSize(520, 330)
        self.resize(580, 380)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(13)

        title = QLabel("Marca d'agua textual", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            f"Documento: {source_name}. Informe o texto e escolha se deseja "
            "continuar editando ou salvar o resultado.",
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

        text_title = QLabel("Texto da marca", text_card)
        text_title.setObjectName("dialogSectionTitle")
        text_layout.addWidget(text_title)

        self.text_edit = QLineEdit(text_card)
        self.text_edit.setObjectName("watermarkTextField")
        self.text_edit.setAccessibleName("Texto da marca d'agua")
        self.text_edit.setPlaceholderText("Ex.: CONFIDENCIAL")
        self.text_edit.setMaxLength(160)
        text_title.setBuddy(self.text_edit)
        text_layout.addWidget(self.text_edit)
        root.addWidget(text_card)

        destination_card = QFrame(self)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(8)

        destination_title = QLabel("Depois de aplicar", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        self.result_mode_combo = QComboBox(destination_card)
        self.result_mode_combo.setAccessibleName("Destino da marca d'água")
        self.result_mode_combo.addItem("Continuar editando", "continue")
        self.result_mode_combo.addItem("Salvar como novo arquivo", "save")
        destination_layout.addWidget(self.result_mode_combo)

        destination_row = QHBoxLayout()
        self.destination_edit = QLineEdit(destination_card)
        self.destination_edit.setObjectName("destinationField")
        self.destination_edit.setAccessibleName("Arquivo de destino")
        self.destination_edit.setReadOnly(True)
        self.destination_edit.setText(str(self._destination))
        destination_title.setBuddy(self.destination_edit)
        self.browse_button = QPushButton("Escolher arquivo", destination_card)
        self.browse_button.setObjectName("dialogSecondaryButton")
        self.browse_button.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_DialogSaveButton)
        )
        self.browse_button.setToolTip("Escolher onde salvar o PDF com marca d'agua")
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        root.addWidget(destination_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da marca d'agua")
        root.addWidget(self.validation_label)
        root.addStretch(1)

        if config is not None:
            self.text_edit.setText(config.text)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        if config is not None and config.has_content:
            self.remove_button = self.button_box.addButton(
                "Remover", QDialogButtonBox.ButtonRole.ActionRole
            )
            self.remove_button.setObjectName("dialogSecondaryButton")
            self.remove_button.setToolTip("Remover a marca d'água do documento")
            self.remove_button.clicked.connect(self._on_remove_clicked)

        self.accept_button = self.button_box.addButton(
            "Aplicar marca", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.text_edit.textChanged.connect(self._update_controls)
        self.result_mode_combo.currentIndexChanged.connect(self._update_controls)
        self.browse_button.clicked.connect(self.choose_destination)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.text_edit, self.result_mode_combo)
        self.setTabOrder(self.result_mode_combo, self.browse_button)
        self.setTabOrder(self.browse_button, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)
        self._update_controls()

    @Slot()
    def _on_remove_clicked(self) -> None:
        self._remove_requested = True
        super().accept()

    @property
    def remove_requested(self) -> bool:
        return self._remove_requested

    def get_config(self) -> TextWatermarkConfig:
        return TextWatermarkConfig(text=self.watermark_text)

    @property
    def watermark_text(self) -> str:
        return self.text_edit.text().strip()

    @property
    def destination(self) -> Path | None:
        return self._destination

    @property
    def continue_editing(self) -> bool:
        return self.result_mode_combo.currentData() == "continue"

    @Slot()
    def choose_destination(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF com marca d'agua",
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
        if not self.accept_button.isEnabled():
            return
        super().accept()

    @Slot()
    def _update_controls(self) -> None:
        has_text = bool(self.watermark_text)
        has_destination = self.continue_editing or self._destination is not None
        ready = has_text and has_destination
        self.destination_edit.setEnabled(not self.continue_editing)
        self.browse_button.setEnabled(not self.continue_editing)
        self.accept_button.setEnabled(ready)
        if not has_text:
            self._set_validation("Informe o texto da marca d'agua.", "neutral")
        elif not has_destination:
            self._set_validation("Escolha o arquivo de destino.", "neutral")
        elif self.continue_editing:
            self._set_validation(
                "A marca será aplicada e o documento continuará aberto para edição.",
                "ready",
            )
        else:
            self._set_validation("Pronto para salvar uma cópia com marca d'água.", "ready")

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)
