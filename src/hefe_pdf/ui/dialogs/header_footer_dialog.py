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
    QScrollArea,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.models.header_footer_config import HeaderFooterConfig
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet
from hefe_pdf.ui.widgets import StepSpinBox


class HeaderFooterDialog(QDialog):
    """Collect header and footer options for a new local PDF copy."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        source_name: str,
        page_count: int,
        initial_destination: str | Path,
        config: HeaderFooterConfig | None = None,
    ) -> None:
        super().__init__(parent)
        if page_count < 1:
            raise ValueError("O documento deve ter pelo menos uma página.")

        self.page_count = page_count
        self._destination = Path(initial_destination)
        self._remove_requested = False

        self.setObjectName("headerFooterDialog")
        self.setWindowTitle("Cabeçalho e rodapé")
        self.setModal(True)
        self.setMinimumSize(560, 480)
        self.resize(680, 620)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 18)
        root.setSpacing(12)

        title = QLabel("Cabeçalho e rodapé", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            f"Documento: {source_name}. Configure os textos e escolha se deseja "
            "continuar editando ou salvar o resultado.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        self.scroll_area = QScrollArea(self)
        self.scroll_area.setObjectName("dialogScroll")
        self.scroll_area.setAccessibleName("Configuracoes de cabecalho e rodape")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget(self.scroll_area)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 5, 2)
        content_layout.setSpacing(12)

        options_card = QFrame(content)
        options_card.setObjectName("dialogCard")
        options_layout = QGridLayout(options_card)
        options_layout.setContentsMargins(16, 14, 16, 16)
        options_layout.setHorizontalSpacing(12)
        options_layout.setVerticalSpacing(9)

        options_title = QLabel("Conteúdo e apresentação", options_card)
        options_title.setObjectName("dialogSectionTitle")
        options_layout.addWidget(options_title, 0, 0, 1, 2)

        header_label = QLabel("Cabeçalho:", options_card)
        self.header_edit = QLineEdit(options_card)
        self.header_edit.setAccessibleName("Texto do cabeçalho")
        self.header_edit.setMaxLength(200)
        self.header_edit.setPlaceholderText("Texto opcional no topo")
        header_label.setBuddy(self.header_edit)
        options_layout.addWidget(header_label, 1, 0)
        options_layout.addWidget(self.header_edit, 1, 1)

        header_position_label = QLabel("Posição do cabeçalho:", options_card)
        self.header_alignment_combo = self._alignment_combo(
            "Alinhamento do cabeçalho",
            options_card,
        )
        header_position_label.setBuddy(self.header_alignment_combo)
        options_layout.addWidget(header_position_label, 2, 0)
        options_layout.addWidget(self.header_alignment_combo, 2, 1)

        footer_label = QLabel("Rodapé:", options_card)
        self.footer_edit = QLineEdit(options_card)
        self.footer_edit.setAccessibleName("Texto do rodapé")
        self.footer_edit.setMaxLength(200)
        self.footer_edit.setPlaceholderText("Texto opcional na base")
        footer_label.setBuddy(self.footer_edit)
        options_layout.addWidget(footer_label, 3, 0)
        options_layout.addWidget(self.footer_edit, 3, 1)

        footer_position_label = QLabel("Posição do rodapé:", options_card)
        self.footer_alignment_combo = self._alignment_combo(
            "Alinhamento do rodapé",
            options_card,
        )
        footer_position_label.setBuddy(self.footer_alignment_combo)
        options_layout.addWidget(footer_position_label, 4, 0)
        options_layout.addWidget(self.footer_alignment_combo, 4, 1)

        scope_label = QLabel("Aplicar em:", options_card)
        self.scope_combo = QComboBox(options_card)
        self.scope_combo.setAccessibleName("Páginas que receberão cabeçalho e rodapé")
        self.scope_combo.addItem("Todas as páginas", "all")
        self.scope_combo.addItem("Páginas pares", "even")
        self.scope_combo.addItem("Páginas ímpares", "odd")
        self.scope_combo.addItem("Intervalo personalizado", "custom")
        scope_label.setBuddy(self.scope_combo)
        options_layout.addWidget(scope_label, 5, 0)
        options_layout.addWidget(self.scope_combo, 5, 1)

        range_label = QLabel("Intervalo:", options_card)
        self.range_edit = QLineEdit(options_card)
        self.range_edit.setAccessibleName("Intervalo de páginas")
        self.range_edit.setPlaceholderText("Ex.: 1-3, 5")
        range_label.setBuddy(self.range_edit)
        options_layout.addWidget(range_label, 6, 0)
        options_layout.addWidget(self.range_edit, 6, 1)

        font_label = QLabel("Fonte:", options_card)
        self.font_combo = QComboBox(options_card)
        self.font_combo.setAccessibleName("Fonte do cabeçalho e rodapé")
        self.font_combo.addItem("Helvetica", "Helvetica")
        self.font_combo.addItem("Helvetica em negrito", "Helvetica-Bold")
        self.font_combo.addItem("Times", "Times-Roman")
        self.font_combo.addItem("Courier", "Courier")
        font_label.setBuddy(self.font_combo)
        options_layout.addWidget(font_label, 7, 0)
        options_layout.addWidget(self.font_combo, 7, 1)

        size_label = QLabel("Tamanho:", options_card)
        self.font_size_spin = StepSpinBox(options_card)
        self.font_size_spin.setAccessibleName("Tamanho da fonte")
        self.font_size_spin.setRange(6, 72)
        self.font_size_spin.setValue(10)
        self.font_size_spin.setSuffix(" pt")
        size_label.setBuddy(self.font_size_spin)
        options_layout.addWidget(size_label, 8, 0)
        options_layout.addWidget(self.font_size_spin, 8, 1)

        color_label = QLabel("Cor:", options_card)
        self.color_edit = QLineEdit("#1A2430", options_card)
        self.color_edit.setAccessibleName("Cor hexadecimal do texto")
        self.color_edit.setPlaceholderText("#RRGGBB")
        color_label.setBuddy(self.color_edit)
        options_layout.addWidget(color_label, 9, 0)
        options_layout.addWidget(self.color_edit, 9, 1)
        content_layout.addWidget(options_card)

        destination_card = QFrame(content)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(8)

        destination_title = QLabel("Depois de aplicar", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        self.result_mode_combo = QComboBox(destination_card)
        self.result_mode_combo.setAccessibleName("Destino do cabeçalho e rodapé")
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
        self.browse_button.setToolTip("Escolher onde salvar o PDF com cabeçalho e rodapé")
        destination_row.addWidget(self.destination_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        content_layout.addWidget(destination_card)
        content_layout.addStretch(1)
        self.scroll_area.setWidget(content)
        root.addWidget(self.scroll_area, 1)

        self.validation_label = QLabel(self)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado do cabeçalho e rodapé")
        self.validation_label.setWordWrap(True)
        root.addWidget(self.validation_label)

        if config is not None:
            self.header_edit.setText(config.header_text)
            self.footer_edit.setText(config.footer_text)
            self._set_combo_data(self.header_alignment_combo, config.header_alignment)
            self._set_combo_data(self.footer_alignment_combo, config.footer_alignment)
            self._set_combo_data(self.scope_combo, config.scope)
            self.range_edit.setText(config.range_text)
            self._set_combo_data(self.font_combo, config.font_name)
            self.font_size_spin.setValue(config.font_size)
            self.color_edit.setText(config.color)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar",
            QDialogButtonBox.ButtonRole.RejectRole,
        )
        if config is not None and config.has_content:
            self.remove_button = self.button_box.addButton(
                "Remover",
                QDialogButtonBox.ButtonRole.ActionRole,
            )
            self.remove_button.setObjectName("dialogSecondaryButton")
            self.remove_button.setToolTip("Remover o cabeçalho e rodapé do documento")
            self.remove_button.clicked.connect(self._on_remove_clicked)

        self.accept_button = self.button_box.addButton(
            "Aplicar textos",
            QDialogButtonBox.ButtonRole.AcceptRole,
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box, alignment=Qt.AlignmentFlag.AlignRight)

        self.browse_button.clicked.connect(self.choose_destination)
        self.result_mode_combo.currentIndexChanged.connect(self._update_controls)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.header_edit.textChanged.connect(self._update_controls)
        self.footer_edit.textChanged.connect(self._update_controls)
        self.scope_combo.currentIndexChanged.connect(self._update_controls)
        self.range_edit.textChanged.connect(self._update_controls)
        self.color_edit.textChanged.connect(self._update_controls)

        self.setTabOrder(self.header_edit, self.header_alignment_combo)
        self.setTabOrder(self.header_alignment_combo, self.footer_edit)
        self.setTabOrder(self.footer_edit, self.footer_alignment_combo)
        self.setTabOrder(self.footer_alignment_combo, self.scope_combo)
        self.setTabOrder(self.scope_combo, self.range_edit)
        self.setTabOrder(self.range_edit, self.font_combo)
        self.setTabOrder(self.font_combo, self.font_size_spin)
        self.setTabOrder(self.font_size_spin, self.color_edit)
        self.setTabOrder(self.color_edit, self.result_mode_combo)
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

    @property
    def scope(self) -> str:
        return str(self.scope_combo.currentData())

    @property
    def range_text(self) -> str:
        return self.range_edit.text().strip()

    def get_config(self) -> HeaderFooterConfig:
        return HeaderFooterConfig(
            header_text=self.header_text,
            footer_text=self.footer_text,
            header_alignment=self.header_alignment,
            footer_alignment=self.footer_alignment,
            scope=self.scope,
            range_text=self.range_text,
            font_name=self.font_name,
            font_size=self.font_size,
            color=self.color,
        )

    @staticmethod
    def _set_combo_data(combo: QComboBox, value: str) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    @property
    def destination(self) -> Path | None:

        return self._destination

    @property
    def continue_editing(self) -> bool:
        return self.result_mode_combo.currentData() == "continue"

    @property
    def header_text(self) -> str:
        return self.header_edit.text().strip()

    @property
    def footer_text(self) -> str:
        return self.footer_edit.text().strip()

    @property
    def header_alignment(self) -> str:
        return str(self.header_alignment_combo.currentData())

    @property
    def footer_alignment(self) -> str:
        return str(self.footer_alignment_combo.currentData())

    @property
    def font_name(self) -> str:
        return str(self.font_combo.currentData())

    @property
    def font_size(self) -> int:
        return int(self.font_size_spin.value())

    @property
    def color(self) -> str:
        return self.color_edit.text().strip().upper()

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

    @Slot()
    def choose_destination(self) -> None:
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar PDF com cabeçalho e rodapé",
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
        has_text = bool(self.header_text or self.footer_text)
        valid_color = re.fullmatch(r"#[0-9A-Fa-f]{6}", self.color) is not None
        valid_pages = bool(self.page_numbers)
        has_destination = self.continue_editing or self._destination is not None
        ready = has_destination and has_text and valid_color and valid_pages
        self.destination_edit.setEnabled(not self.continue_editing)
        self.browse_button.setEnabled(not self.continue_editing)
        self.accept_button.setEnabled(ready)
        if ready:
            self._set_validation(
                f"Pronto para aplicar em {len(self.page_numbers)} página(s).",
                "ready",
            )
        elif not has_text:
            self._set_validation(
                "Informe pelo menos o cabeçalho ou o rodapé.",
                "neutral",
            )
        elif not valid_color:
            self._set_validation("Informe a cor no formato #RRGGBB.", "error")
        elif custom_scope:
            self._set_validation(
                "Informe um intervalo válido, como 1-3, 5.",
                "error",
            )
        else:
            self._set_validation("Escolha o arquivo de destino.", "neutral")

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

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setAccessibleDescription(message)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)

    @staticmethod
    def _alignment_combo(accessible_name: str, parent: QWidget) -> QComboBox:
        combo = QComboBox(parent)
        combo.setAccessibleName(accessible_name)
        combo.addItem("Esquerda", "left")
        combo.addItem("Centro", "center")
        combo.addItem("Direita", "right")
        combo.setCurrentIndex(1)
        return combo
