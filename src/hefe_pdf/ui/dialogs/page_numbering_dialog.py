from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet
from hefe_pdf.ui.widgets import StepSpinBox


class PageNumberingDialog(QDialog):
    """Collect page-numbering options and the desired result flow."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        source_name: str,
        page_count: int,
        initial_destination: str | Path,
    ) -> None:
        super().__init__(parent)
        if page_count < 1:
            raise ValueError("O documento deve ter pelo menos uma pagina.")

        self.page_count = page_count
        self._destination = Path(initial_destination)

        self.setObjectName("pageNumberingDialog")
        self.setWindowTitle("Numeracao de paginas")
        self.setModal(True)
        self.setMinimumSize(540, 380)
        self.resize(620, 430)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(13)

        title = QLabel("Numeracao de paginas", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            f"Documento: {source_name}. Configure a numeração e escolha se deseja "
            "continuar editando ou salvar o resultado.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        options_card = QFrame(self)
        options_card.setObjectName("dialogCard")
        options_layout = QGridLayout(options_card)
        options_layout.setContentsMargins(16, 14, 16, 16)
        options_layout.setHorizontalSpacing(12)
        options_layout.setVerticalSpacing(10)

        options_title = QLabel("Configuracao", options_card)
        options_title.setObjectName("dialogSectionTitle")
        options_layout.addWidget(options_title, 0, 0, 1, 2)

        start_label = QLabel("Numero inicial:", options_card)
        self.start_spin = StepSpinBox(options_card)
        self.start_spin.setObjectName("numberField")
        self.start_spin.setAccessibleName("Numero inicial")
        self.start_spin.setRange(1, 99999)
        self.start_spin.setValue(1)
        start_label.setBuddy(self.start_spin)
        options_layout.addWidget(start_label, 1, 0)
        options_layout.addWidget(self.start_spin, 1, 1)

        format_label = QLabel("Formato:", options_card)
        self.format_combo = QComboBox(options_card)
        self.format_combo.setAccessibleName("Formato da numeracao")
        self.format_combo.addItem("1", "{page}")
        self.format_combo.addItem("1 / 3", "{page} / {total}")
        self.format_combo.addItem("Documento - Pagina 1", "Documento - Pagina {page}")
        self.format_combo.addItem("Pagina 1", "Pagina {page}")
        self.format_combo.addItem("Pagina 1 de 3", "Pagina {page} de {total}")
        format_label.setBuddy(self.format_combo)
        options_layout.addWidget(format_label, 2, 0)
        options_layout.addWidget(self.format_combo, 2, 1)

        position_label = QLabel("Posicao:", options_card)
        self.position_combo = QComboBox(options_card)
        self.position_combo.setAccessibleName("Posicao da numeracao")
        self.position_combo.addItem("Rodape central", "bottom-center")
        self.position_combo.addItem("Rodape esquerdo", "bottom-left")
        self.position_combo.addItem("Rodape direito", "bottom-right")
        self.position_combo.addItem("Topo central", "top-center")
        self.position_combo.addItem("Topo esquerdo", "top-left")
        self.position_combo.addItem("Topo direito", "top-right")
        position_label.setBuddy(self.position_combo)
        options_layout.addWidget(position_label, 3, 0)
        options_layout.addWidget(self.position_combo, 3, 1)

        scope_label = QLabel("Aplicar em:", options_card)
        self.scope_combo = QComboBox(options_card)
        self.scope_combo.setAccessibleName("Paginas que receberao numeracao")
        self.scope_combo.addItem("Todas as paginas", "all")
        self.scope_combo.addItem("Paginas pares", "even")
        self.scope_combo.addItem("Paginas impares", "odd")
        self.scope_combo.addItem("Intervalo personalizado", "custom")
        scope_label.setBuddy(self.scope_combo)
        options_layout.addWidget(scope_label, 4, 0)
        options_layout.addWidget(self.scope_combo, 4, 1)

        range_label = QLabel("Intervalo:", options_card)
        self.range_edit = QLineEdit(options_card)
        self.range_edit.setAccessibleName("Intervalo de paginas")
        self.range_edit.setPlaceholderText("Ex.: 1-3, 5")
        range_label.setBuddy(self.range_edit)

        font_label = QLabel("Tamanho:", options_card)
        self.font_size_spin = StepSpinBox(options_card)
        self.font_size_spin.setAccessibleName("Tamanho da fonte da numeracao")
        self.font_size_spin.setRange(6, 72)
        self.font_size_spin.setValue(10)
        self.font_size_spin.setSuffix(" pt")
        font_label.setBuddy(self.font_size_spin)
        options_layout.addWidget(font_label, 6, 0)
        options_layout.addWidget(self.font_size_spin, 6, 1)

        color_label = QLabel("Cor:", options_card)
        self.color_edit = QLineEdit("#1A2430", options_card)
        self.color_edit.setAccessibleName("Cor hexadecimal da numeracao")
        self.color_edit.setPlaceholderText("#RRGGBB")
        color_label.setBuddy(self.color_edit)
        options_layout.addWidget(color_label, 7, 0)
        options_layout.addWidget(self.color_edit, 7, 1)

        opacity_label = QLabel("Opacidade:", options_card)
        self.opacity_spin = StepSpinBox(options_card)
        self.opacity_spin.setRange(10, 100)
        self.opacity_spin.setValue(72)
        self.opacity_spin.setSuffix("%")
        options_layout.addWidget(opacity_label, 8, 0)
        options_layout.addWidget(self.opacity_spin, 8, 1)
        options_layout.addWidget(range_label, 5, 0)
        options_layout.addWidget(self.range_edit, 5, 1)
        root.addWidget(options_card)

        destination_card = QFrame(self)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(8)

        destination_title = QLabel("Depois de aplicar", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        self.result_mode_combo = QComboBox(destination_card)
        self.result_mode_combo.setAccessibleName("Destino da numeração")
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
        self.browse_button.setToolTip("Escolher onde salvar o PDF numerado")
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        root.addWidget(destination_card)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da numeracao")
        root.addWidget(self.validation_label)
        root.addStretch(1)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Aplicar numeracao", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.browse_button.clicked.connect(self.choose_destination)
        self.result_mode_combo.currentIndexChanged.connect(self._update_controls)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.start_spin.valueChanged.connect(self._update_controls)
        self.format_combo.currentIndexChanged.connect(self._update_controls)
        self.font_size_spin.valueChanged.connect(self._update_controls)
        self.color_edit.textChanged.connect(self._update_controls)
        self.opacity_spin.valueChanged.connect(self._update_controls)
        self.position_combo.currentIndexChanged.connect(self._update_controls)
        self.scope_combo.currentIndexChanged.connect(self._update_controls)
        self.range_edit.textChanged.connect(self._update_controls)

        self.setTabOrder(self.start_spin, self.format_combo)
        self.setTabOrder(self.format_combo, self.position_combo)
        self.setTabOrder(self.position_combo, self.result_mode_combo)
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
    def start_number(self) -> int:
        return int(self.start_spin.value())

    @property
    def position(self) -> str:
        return str(self.position_combo.currentData())

    @property
    def number_format(self) -> str:
        return str(self.format_combo.currentData())

    @property
    def font_size(self) -> int:
        return int(self.font_size_spin.value())

    @property
    def color(self) -> str:
        return self.color_edit.text().strip().upper()

    @property
    def opacity(self) -> float:
        return self.opacity_spin.value() / 100

    @property
    def page_numbers(self) -> tuple[int, ...]:
        scope = str(self.scope_combo.currentData())
        if scope == "all":
            return tuple(range(self.page_count))
        if scope == "even":
            return tuple(page for page in range(self.page_count) if (page + 1) % 2 == 0)
        if scope == "odd":
            return tuple(page for page in range(self.page_count) if (page + 1) % 2 == 1)
        return self._parse_custom_range(self.range_edit.text())

    def _parse_custom_range(self, expression: str) -> tuple[int, ...]:
        pages: set[int] = set()
        try:
            for part in expression.split(","):
                token = part.strip()
                if not token:
                    return ()
                bounds = token.split("-", maxsplit=1)
                start = int(bounds[0])
                end = int(bounds[1]) if len(bounds) == 2 else start
                if start < 1 or end < start or end > self.page_count:
                    return ()
                pages.update(range(start - 1, end))
        except ValueError:
            return ()
        return tuple(sorted(pages))

    @Slot()
    def choose_destination(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF numerado",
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
        custom_scope = self.scope_combo.currentData() == "custom"
        self.range_edit.setEnabled(custom_scope)
        valid_color = re.fullmatch(r"#[0-9A-Fa-f]{6}", self.color) is not None
        has_destination = self.continue_editing or self._destination is not None
        ready = has_destination and bool(self.page_numbers) and valid_color
        self.destination_edit.setEnabled(not self.continue_editing)
        self.browse_button.setEnabled(not self.continue_editing)
        self.accept_button.setEnabled(ready)
        if ready:
            preview = self.number_format.format(
                page=self.start_number,
                total=self.start_number + self.page_count - 1,
            )
            action = "continuar editando" if self.continue_editing else "salvar uma nova cópia"
            self._set_validation(f"Pronto para aplicar: {preview} e {action}.", "ready")
        elif not valid_color:
            self._set_validation("Informe a cor no formato #RRGGBB.", "error")
        elif custom_scope:
            self._set_validation("Informe um intervalo valido, como 1-3, 5.", "error")
        else:
            self._set_validation("Escolha o arquivo de destino.", "neutral")

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)
