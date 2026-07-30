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

from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class CompressPdfDialog(QDialog):
    """Collect compression level and choose whether editing should continue."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        source_name: str,
        initial_destination: str | Path,
    ) -> None:
        super().__init__(parent)
        self._destination = Path(initial_destination)

        self.setObjectName("compressPdfDialog")
        self.setWindowTitle("Compactar PDF")
        self.setModal(True)
        self.setMinimumSize(520, 350)
        self.resize(600, 400)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(13)

        title = QLabel("Compactar PDF", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            f"Documento: {source_name}. Escolha o nível de compactação e se deseja "
            "continuar editando ou salvar o resultado.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        options_card = QFrame(self)
        options_card.setObjectName("dialogCard")
        options_layout = QVBoxLayout(options_card)
        options_layout.setContentsMargins(16, 14, 16, 16)
        options_layout.setSpacing(8)

        options_title = QLabel("Nivel de compactacao", options_card)
        options_title.setObjectName("dialogSectionTitle")
        options_layout.addWidget(options_title)

        self.level_combo = QComboBox(options_card)
        self.level_combo.setAccessibleName("Nivel de compactacao")
        self.level_combo.addItem("Normal - preserva metadados", "normal")
        self.level_combo.addItem("Forte - recomprime imagens", "strong")
        self.level_combo.addItem("Maxima - menor tamanho, menor nitidez", "maximum")
        options_title.setBuddy(self.level_combo)
        options_layout.addWidget(self.level_combo)

        hint = QLabel(
            "A reducao depende do conteudo. Os modos Forte e Maxima reduzem imagens "
            "grandes e podem diminuir a nitidez, especialmente em documentos escaneados.",
            options_card,
        )
        hint.setObjectName("dialogHint")
        hint.setWordWrap(True)
        options_layout.addWidget(hint)
        root.addWidget(options_card)

        destination_card = QFrame(self)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(8)

        destination_title = QLabel("Depois de compactar", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        self.result_mode_combo = QComboBox(destination_card)
        self.result_mode_combo.setAccessibleName("Destino da compactação")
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
        self.browse_button.setToolTip("Escolher onde salvar o PDF compactado")
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        root.addWidget(destination_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da compactacao")
        root.addWidget(self.validation_label)
        root.addStretch(1)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Compactar", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.browse_button.clicked.connect(self.choose_destination)
        self.result_mode_combo.currentIndexChanged.connect(self._update_controls)
        self.level_combo.currentIndexChanged.connect(self._update_controls)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.level_combo, self.result_mode_combo)
        self.setTabOrder(self.result_mode_combo, self.browse_button)
        self.setTabOrder(self.browse_button, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)
        self._update_controls()

    @property
    def destination(self) -> Path | None:
        return self._destination

    @property
    def continue_editing(self) -> bool:
        return self.result_mode_combo.currentData() == "continue"

    @property
    def compression_level(self) -> str:
        return str(self.level_combo.currentData())

    @Slot()
    def choose_destination(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF compactado",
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
        ready = self.continue_editing or self._destination is not None
        self.destination_edit.setEnabled(not self.continue_editing)
        self.browse_button.setEnabled(not self.continue_editing)
        self.accept_button.setEnabled(ready)
        if ready:
            action = "continuar editando" if self.continue_editing else "salvar uma nova cópia"
            self._set_validation(f"Pronto para compactar e {action}.", "ready")
        else:
            self._set_validation("Escolha o arquivo de destino.", "neutral")

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)
