from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.services.output_naming import build_output_stem
from hefe_pdf.services.pdf_export_service import parse_page_ranges
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class SplitPdfDialog(QDialog):
    """Collect a split mode and destination for the active logical document.

    ``selected_pages`` and the exposed ``groups`` use zero-based logical page
    positions. Numbers presented or typed by the user remain one-based.
    """

    MODE_ALL = "all"
    MODE_INTERVALS = "intervals"
    MODE_SELECTED = "selected"

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        page_count: int,
        selected_pages: Iterable[int] = (),
        source_name: str = "Documento aberto",
        initial_directory: str | Path | None = None,
    ) -> None:
        super().__init__(parent)
        if page_count < 1:
            raise ValueError("O documento deve ter pelo menos uma página.")

        normalized_selection = tuple(sorted({int(page) for page in selected_pages}))
        if any(page < 0 or page >= page_count for page in normalized_selection):
            raise ValueError("A seleção contém uma página fora do documento.")

        self.page_count = page_count
        self._selected_pages = normalized_selection
        self._directory: Path | None = None
        self._source_stem = Path(source_name).stem or "documento"

        self.setObjectName("splitPdfDialog")
        self.setWindowTitle("Separar PDF")
        self.setModal(True)
        self.setMinimumSize(620, 480)
        self.resize(700, 600)
        self.setSizeGripEnabled(False)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(14)

        title = QLabel("Separar PDF", self)
        title.setObjectName("dialogTitle")
        root.addWidget(title)

        description = QLabel(
            f"{source_name}  •  {page_count} "
            + ("página" if page_count == 1 else "páginas")
            + ". Escolha como os novos arquivos serão criados.",
            self,
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        description.setAccessibleName("Resumo do documento")
        root.addWidget(description)

        scroll = QScrollArea(self)
        scroll.setObjectName("dialogScroll")
        scroll.setAccessibleName("Configurações de separação")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget(scroll)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 2, 5, 2)
        content_layout.setSpacing(12)

        mode_card = QFrame(content)
        mode_card.setObjectName("dialogCard")
        mode_layout = QVBoxLayout(mode_card)
        mode_layout.setContentsMargins(16, 14, 16, 16)
        mode_layout.setSpacing(7)

        mode_title = QLabel("Modo de separação", mode_card)
        mode_title.setObjectName("dialogSectionTitle")
        mode_layout.addWidget(mode_title)

        self.mode_group = QButtonGroup(self)
        self.all_pages_radio = QRadioButton("Uma página por arquivo", mode_card)
        self.all_pages_radio.setAccessibleDescription(
            "Cria um arquivo PDF separado para cada página do documento"
        )
        self.intervals_radio = QRadioButton("Arquivos por intervalo", mode_card)
        self.intervals_radio.setAccessibleDescription(
            "Cria um arquivo para cada intervalo informado, separado por vírgula"
        )
        self.selected_radio = QRadioButton("Páginas selecionadas em um arquivo", mode_card)
        self.selected_radio.setAccessibleDescription(
            "Cria um único PDF contendo as páginas selecionadas no editor"
        )
        self.mode_group.addButton(self.all_pages_radio)
        self.mode_group.addButton(self.intervals_radio)
        self.mode_group.addButton(self.selected_radio)
        self.all_pages_radio.setProperty("mode", self.MODE_ALL)
        self.intervals_radio.setProperty("mode", self.MODE_INTERVALS)
        self.selected_radio.setProperty("mode", self.MODE_SELECTED)
        self.all_pages_radio.setChecked(True)
        mode_layout.addWidget(self.all_pages_radio)
        mode_layout.addWidget(self.intervals_radio)

        interval_row = QHBoxLayout()
        interval_row.setContentsMargins(24, 0, 0, 5)
        interval_label = QLabel("Intervalos:", mode_card)
        self.interval_input = QLineEdit(mode_card)
        self.interval_input.setObjectName("rangeField")
        self.interval_input.setAccessibleName("Intervalos de páginas")
        self.interval_input.setPlaceholderText("Ex.: 1-3, 5, 8-10")
        self.interval_input.setToolTip(
            "Separe por vírgulas. Cada item cria um arquivo: 1-3, 5, 8-10."
        )
        interval_label.setBuddy(self.interval_input)
        interval_row.addWidget(interval_label)
        interval_row.addWidget(self.interval_input, 1)
        mode_layout.addLayout(interval_row)

        mode_layout.addWidget(self.selected_radio)
        selected_text = (
            "Páginas selecionadas: " + self._format_page_ranges(self._selected_pages)
            if self._selected_pages
            else "Nenhuma página está selecionada no editor."
        )
        self.selected_pages_label = QLabel(selected_text, mode_card)
        self.selected_pages_label.setObjectName("dialogHint")
        self.selected_pages_label.setContentsMargins(24, 0, 0, 3)
        self.selected_pages_label.setWordWrap(True)
        mode_layout.addWidget(self.selected_pages_label)
        if not self._selected_pages:
            self.selected_radio.setEnabled(False)
            self.selected_radio.setAccessibleDescription(
                "Indisponível porque nenhuma página está selecionada no editor"
            )
        else:
            self.selected_radio.setChecked(True)
        content_layout.addWidget(mode_card)

        destination_card = QFrame(content)
        destination_card.setObjectName("dialogCard")
        destination_layout = QVBoxLayout(destination_card)
        destination_layout.setContentsMargins(16, 14, 16, 16)
        destination_layout.setSpacing(9)
        destination_title = QLabel("Pasta de destino", destination_card)
        destination_title.setObjectName("dialogSectionTitle")
        destination_layout.addWidget(destination_title)

        destination_row = QHBoxLayout()
        self.directory_edit = QLineEdit(destination_card)
        self.directory_edit.setObjectName("destinationField")
        self.directory_edit.setAccessibleName("Pasta de destino")
        self.directory_edit.setReadOnly(True)
        self.directory_edit.setPlaceholderText("Escolha onde salvar os novos PDFs")
        destination_title.setBuddy(self.directory_edit)
        self.browse_button = QPushButton("Escolher pasta", destination_card)
        self.browse_button.setObjectName("dialogSecondaryButton")
        self.browse_button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_DirOpenIcon))
        self.browse_button.setToolTip("Escolher uma pasta local para os PDFs separados")
        self.browse_button.setAccessibleDescription(self.browse_button.toolTip())
        destination_row.addWidget(self.directory_edit, 1)
        destination_row.addWidget(self.browse_button)
        destination_layout.addLayout(destination_row)
        content_layout.addWidget(destination_card)

        naming_card = QFrame(content)
        naming_card.setObjectName("dialogCard")
        naming_layout = QVBoxLayout(naming_card)
        naming_layout.setContentsMargins(16, 14, 16, 16)
        naming_layout.setSpacing(9)
        naming_title = QLabel("Personalização dos nomes", naming_card)
        naming_title.setObjectName("dialogSectionTitle")
        naming_layout.addWidget(naming_title)

        naming_row = QHBoxLayout()
        self.prefix_edit = QLineEdit(naming_card)
        self.prefix_edit.setAccessibleName("Prefixo dos arquivos")
        self.prefix_edit.setPlaceholderText("Prefixo opcional")
        self.prefix_edit.setMaxLength(41)
        self.suffix_edit = QLineEdit(naming_card)
        self.suffix_edit.setAccessibleName("Sufixo dos arquivos")
        self.suffix_edit.setPlaceholderText("Sufixo opcional")
        self.suffix_edit.setMaxLength(41)
        naming_row.addWidget(self.prefix_edit)
        naming_row.addWidget(self.suffix_edit)
        naming_layout.addLayout(naming_row)
        content_layout.addWidget(naming_card)

        self.summary_label = QLabel(content)
        self.summary_label.setObjectName("dialogHint")
        self.summary_label.setWordWrap(True)
        self.summary_label.setAccessibleName("Resumo dos arquivos de saída")
        content_layout.addWidget(self.summary_label)

        self.validation_label = QLabel(content)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setAccessibleName("Estado da configuração de separação")
        self.validation_label.setWordWrap(True)
        content_layout.addWidget(self.validation_label)
        content_layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self.button_box = QDialogButtonBox(self)
        self.cancel_button = self.button_box.addButton(
            "Cancelar", QDialogButtonBox.ButtonRole.RejectRole
        )
        self.accept_button = self.button_box.addButton(
            "Separar PDF", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.accept_button.setObjectName("dialogPrimaryButton")
        self.accept_button.setAccessibleDescription(
            "Confirma o modo e continua para criar os PDFs separados"
        )
        self.accept_button.setDefault(True)
        root.addWidget(self.button_box)

        self.all_pages_radio.toggled.connect(self._on_mode_changed)
        self.intervals_radio.toggled.connect(self._on_mode_changed)
        self.selected_radio.toggled.connect(self._on_mode_changed)
        self.interval_input.textChanged.connect(self._validate)
        self.browse_button.clicked.connect(self.choose_directory)
        self.prefix_edit.textChanged.connect(self._validate)
        self.suffix_edit.textChanged.connect(self._validate)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)

        self.setTabOrder(self.all_pages_radio, self.intervals_radio)
        self.setTabOrder(self.intervals_radio, self.interval_input)
        self.setTabOrder(self.interval_input, self.selected_radio)
        self.setTabOrder(self.selected_radio, self.browse_button)
        self.setTabOrder(self.browse_button, self.prefix_edit)
        self.setTabOrder(self.prefix_edit, self.suffix_edit)
        self.setTabOrder(self.suffix_edit, self.cancel_button)
        self.setTabOrder(self.cancel_button, self.accept_button)

        if initial_directory is not None:
            self.set_directory(initial_directory)
        self._on_mode_changed()

    @property
    def mode(self) -> str:
        checked = self.mode_group.checkedButton()
        return str(checked.property("mode")) if checked is not None else self.MODE_ALL

    @property
    def groups(self) -> tuple[tuple[int, ...], ...]:
        """Return zero-based page groups for the selected mode, or empty if invalid."""

        try:
            return self._groups_for_current_mode()
        except ValueError:
            return ()

    @property
    def directory(self) -> Path | None:
        return self._directory

    @property
    def output_prefix(self) -> str:
        return self.prefix_edit.text().strip()

    @property
    def output_suffix(self) -> str:
        return self.suffix_edit.text().strip()

    @Slot()
    def choose_directory(self) -> None:
        initial = self._directory or Path.home() / "Documents"
        if not initial.is_dir():
            initial = Path.home()
        selected = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de destino",
            str(initial),
            QFileDialog.Option.ShowDirsOnly,
        )
        if selected:
            self.set_directory(selected)

    def set_directory(self, directory: str | Path) -> None:
        path = Path(directory)
        if path.is_dir():
            self._directory = path
            self.directory_edit.setText(str(path))
            self.directory_edit.setToolTip(str(path))
            self.directory_edit.setAccessibleDescription(f"Pasta escolhida: {path.name}")
        else:
            self._directory = None
            self.directory_edit.clear()
            self.directory_edit.setAccessibleDescription("A pasta escolhida não existe")
        self._validate()

    def accept(self) -> None:
        if not self._validate(show_error=True):
            if self.mode == self.MODE_INTERVALS and not self.groups:
                self.interval_input.setFocus()
            else:
                self.browse_button.setFocus()
            return
        super().accept()

    @Slot()
    def _on_mode_changed(self) -> None:
        interval_mode = self.mode == self.MODE_INTERVALS
        self.interval_input.setEnabled(interval_mode)
        self._validate()

    @Slot()
    def _validate(self, *, show_error: bool = False) -> bool:
        try:
            groups = self._groups_for_current_mode()
        except ValueError as error:
            message = str(error).strip() or "Informe intervalos de páginas válidos."
            self.interval_input.setAccessibleDescription(message)
            self._set_validation(message, "error" if show_error else "neutral")
            self.summary_label.setText("Informe quais páginas devem formar cada arquivo.")
            self.accept_button.setEnabled(False)
            return False

        try:
            preview_stem = build_output_stem(
                self._source_stem,
                prefix=self.output_prefix,
                suffix=self.output_suffix,
            )
        except ValueError as error:
            self._set_validation(str(error), "error" if show_error else "neutral")
            self.summary_label.setText("Revise o prefixo e o sufixo dos arquivos.")
            self.accept_button.setEnabled(False)
            return False

        self.interval_input.setAccessibleDescription(
            "Cada item separado por vírgula será salvo como um arquivo PDF."
        )
        file_count = len(groups)
        page_total = sum(len(group) for group in groups)
        file_word = "arquivo" if file_count == 1 else "arquivos"
        page_word = "página" if page_total == 1 else "páginas"
        self.summary_label.setText(
            f"Resultado previsto: {file_count} {file_word}, contendo {page_total} {page_word}. "
            f"Exemplo de nome: {preview_stem}_pagina_001.pdf."
        )

        if self._directory is None:
            self._set_validation(
                "Escolha uma pasta de destino para continuar.",
                "error" if show_error else "neutral",
            )
            self.accept_button.setEnabled(False)
            return False

        self._set_validation(
            "Configuração pronta. Os arquivos originais não serão alterados.",
            "ready",
        )
        self.accept_button.setEnabled(True)
        return True

    def _groups_for_current_mode(self) -> tuple[tuple[int, ...], ...]:
        if self.mode == self.MODE_ALL:
            return tuple((page,) for page in range(self.page_count))
        if self.mode == self.MODE_SELECTED:
            if not self._selected_pages:
                raise ValueError("Selecione pelo menos uma página no editor.")
            return (self._selected_pages,)
        return parse_page_ranges(self.interval_input.text(), self.page_count)

    def _set_validation(self, message: str, state: str) -> None:
        self.validation_label.setText(message)
        self.validation_label.setAccessibleDescription(message)
        self.validation_label.setProperty("state", state)
        style = self.validation_label.style()
        style.unpolish(self.validation_label)
        style.polish(self.validation_label)

    @staticmethod
    def _format_page_ranges(pages: tuple[int, ...]) -> str:
        if not pages:
            return "nenhuma"
        ranges: list[str] = []
        start = previous = pages[0] + 1
        for page in pages[1:]:
            number = page + 1
            if number == previous + 1:
                previous = number
                continue
            ranges.append(str(start) if start == previous else f"{start}-{previous}")
            start = previous = number
        ranges.append(str(start) if start == previous else f"{start}-{previous}")
        return ", ".join(ranges)
