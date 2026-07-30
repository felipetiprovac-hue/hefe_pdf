from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QPageLayout
from PySide6.QtPrintSupport import (
    QPrinter,
    QPrinterInfo,
    QPrintPreviewWidget,
)
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from hefe_pdf.resources.icons import action_icon
from hefe_pdf.services.pdf_export_service import parse_page_ranges
from hefe_pdf.services.pdf_print_service import PdfPrintService
from hefe_pdf.ui.dialogs._style import operation_dialog_stylesheet


class PrintPreviewDialog(QDialog):
    """Tela propria para configurar e visualizar a impressao."""

    def __init__(
        self,
        snapshot: Path,
        print_service: PdfPrintService,
        *,
        page_count: int,
        current_page: int,
        selected_pages: tuple[int, ...],
        parent: QWidget | None = None,
        printer: QPrinter | None = None,
    ) -> None:
        super().__init__(parent)
        if page_count < 1:
            raise ValueError("O documento deve conter ao menos uma pagina.")

        self._snapshot = Path(snapshot)
        self._print_service = print_service
        self._page_count = page_count
        self._current_document_page = max(0, min(current_page, page_count - 1))
        self._selected_pages = tuple(
            sorted({page for page in selected_pages if 0 <= page < page_count})
        )
        self._printer_infos = {
            info.printerName(): info for info in QPrinterInfo.availablePrinters()
        }
        self._printer = printer or self._create_default_printer()
        self._page_indexes: tuple[int, ...] = tuple(range(page_count))
        self._preview_valid = False

        self.setObjectName("printPreviewDialog")
        self.setWindowTitle("Imprimir")
        self.setModal(True)
        self.setMinimumSize(900, 620)
        self.resize(1120, 760)
        self.setStyleSheet(operation_dialog_stylesheet())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget(self)
        header.setObjectName("printPreviewHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 14, 20, 12)
        title = QLabel("Visualização de impressão", header)
        title.setObjectName("dialogTitle")
        header_layout.addWidget(title)
        header_layout.addStretch(1)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        options = self._build_options_panel()
        body.addWidget(options)
        body.addWidget(self._build_preview_panel(), 1)
        root.addLayout(body, 1)

        footer = QWidget(self)
        footer.setObjectName("printPreviewFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(20, 12, 20, 14)
        self.validation_label = QLabel(footer)
        self.validation_label.setObjectName("dialogValidation")
        self.validation_label.setProperty("state", "neutral")
        footer_layout.addWidget(self.validation_label, 1)
        self.cancel_button = QPushButton("Cancelar", footer)
        self.cancel_button.setObjectName("dialogSecondaryButton")
        self.print_button = QPushButton("Imprimir", footer)
        self.print_button.setObjectName("dialogPrimaryButton")
        self.print_button.setIcon(action_icon("print"))
        footer_layout.addWidget(self.cancel_button)
        footer_layout.addWidget(self.print_button)
        root.addWidget(footer)

        self.cancel_button.clicked.connect(self.reject)
        self.print_button.clicked.connect(self._accept_print)
        self._connect_controls()
        self._sync_printer_capabilities()
        self._sync_page_mode()
        self.preview.setSinglePageViewMode()
        self.preview.fitInView()
        self.preview.updatePreview()

    @property
    def printer(self) -> QPrinter:
        return self._printer

    @property
    def page_indexes(self) -> tuple[int, ...]:
        return self._page_indexes

    def _create_default_printer(self) -> QPrinter:
        default = QPrinterInfo.defaultPrinter()
        if not default.isNull():
            return QPrinter(default, QPrinter.PrinterMode.HighResolution)
        infos = list(self._printer_infos.values())
        if infos:
            return QPrinter(infos[0], QPrinter.PrinterMode.HighResolution)
        return QPrinter(QPrinter.PrinterMode.HighResolution)

    def _build_options_panel(self) -> QFrame:
        panel = QFrame(self)
        panel.setObjectName("printOptionsPanel")
        panel.setFixedWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(7)

        self.printer_combo = self._combo(panel, "Impressora")
        printer_names = list(self._printer_infos)
        if not printer_names and self._printer.printerName():
            printer_names = [self._printer.printerName()]
        self.printer_combo.addItems(printer_names)
        current_name = self._printer.printerName()
        current_index = self.printer_combo.findText(current_name)
        if current_index >= 0:
            self.printer_combo.setCurrentIndex(current_index)
        layout.addWidget(self._label("Impressora", panel))
        layout.addWidget(self.printer_combo)

        self.orientation_combo = self._combo(panel, "Orientação")
        self.orientation_combo.addItem("Retrato", QPageLayout.Orientation.Portrait)
        self.orientation_combo.addItem("Paisagem", QPageLayout.Orientation.Landscape)
        layout.addWidget(self._label("Orientação", panel))
        layout.addWidget(self.orientation_combo)

        self.copies_spin = QSpinBox(panel)
        self.copies_spin.setObjectName("numberField")
        self.copies_spin.setAccessibleName("Número de cópias")
        self.copies_spin.setRange(1, 99)
        self.copies_spin.setValue(1)
        layout.addWidget(self._label("Cópias", panel))
        layout.addWidget(self.copies_spin)

        self.pages_combo = self._combo(panel, "Páginas")
        self.pages_combo.addItem("Todas as páginas", "all")
        self.pages_combo.addItem("Página atual", "current")
        self.pages_combo.addItem("Páginas selecionadas", "selection")
        self.pages_combo.addItem("Intervalo", "range")
        selection_index = self.pages_combo.findData("selection")
        model_item = self.pages_combo.model().item(selection_index)
        if model_item is not None:
            model_item.setEnabled(bool(self._selected_pages))
        layout.addWidget(self._label("Páginas", panel))
        layout.addWidget(self.pages_combo)

        self.range_field = QLineEdit(panel)
        self.range_field.setObjectName("rangeField")
        self.range_field.setAccessibleName("Intervalo de páginas")
        self.range_field.setPlaceholderText("Ex.: 1-3, 5")
        layout.addWidget(self.range_field)

        self.color_combo = self._combo(panel, "Cor")
        self.color_combo.addItem("Colorido", QPrinter.ColorMode.Color)
        self.color_combo.addItem("Escala de cinza", QPrinter.ColorMode.GrayScale)
        layout.addWidget(self._label("Cor", panel))
        layout.addWidget(self.color_combo)

        self.duplex_combo = self._combo(panel, "Frente e verso")
        layout.addWidget(self._label("Frente e verso", panel))
        layout.addWidget(self.duplex_combo)
        layout.addStretch(1)
        return panel

    def _build_preview_panel(self) -> QWidget:
        panel = QWidget(self)
        panel.setObjectName("printPreviewPanel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(8)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)
        self.previous_button = self._tool_button(
            "previous",
            "Página anterior da visualização",
        )
        self.next_button = self._tool_button(
            "next",
            "Próxima página da visualização",
        )
        self.page_label = QLabel("Página 1 de 1", panel)
        self.page_label.setObjectName("printPreviewPageLabel")
        self.page_label.setMinimumWidth(120)
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fit_button = self._tool_button("fit-page", "Ajustar página à visualização")
        self.zoom_out_button = self._tool_button("zoom-out", "Diminuir zoom")
        self.zoom_in_button = self._tool_button("zoom-in", "Aumentar zoom")
        toolbar.addStretch(1)
        toolbar.addWidget(self.previous_button)
        toolbar.addWidget(self.page_label)
        toolbar.addWidget(self.next_button)
        toolbar.addSpacing(12)
        toolbar.addWidget(self.fit_button)
        toolbar.addWidget(self.zoom_out_button)
        toolbar.addWidget(self.zoom_in_button)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        self.preview = QPrintPreviewWidget(self._printer, panel)
        self.preview.setObjectName("printPreview")
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.preview.paintRequested.connect(self._paint_preview)
        self.preview.previewChanged.connect(self._sync_preview_navigation)
        layout.addWidget(self.preview, 1)
        return panel

    def _connect_controls(self) -> None:
        self.printer_combo.currentTextChanged.connect(self._printer_changed)
        self.orientation_combo.currentIndexChanged.connect(self._settings_changed)
        self.copies_spin.valueChanged.connect(self._settings_changed)
        self.pages_combo.currentIndexChanged.connect(self._sync_page_mode)
        self.range_field.textChanged.connect(self._settings_changed)
        self.color_combo.currentIndexChanged.connect(self._settings_changed)
        self.duplex_combo.currentIndexChanged.connect(self._settings_changed)
        self.previous_button.clicked.connect(
            lambda: self.preview.setCurrentPage(max(1, self.preview.currentPage() - 1))
        )
        self.next_button.clicked.connect(
            lambda: self.preview.setCurrentPage(
                min(self.preview.pageCount(), self.preview.currentPage() + 1)
            )
        )
        self.fit_button.clicked.connect(self.preview.fitInView)
        self.zoom_out_button.clicked.connect(lambda: self.preview.zoomOut(1.25))
        self.zoom_in_button.clicked.connect(lambda: self.preview.zoomIn(1.25))

    @Slot()
    def _sync_page_mode(self) -> None:
        custom = self.pages_combo.currentData() == "range"
        self.range_field.setVisible(custom)
        self._settings_changed()

    @Slot()
    def _settings_changed(self) -> None:
        self._apply_printer_settings()
        try:
            pages = self._selected_page_indexes()
        except ValueError as error:
            self._preview_valid = False
            self._set_validation(str(error), state="error")
            self.print_button.setEnabled(False)
            return
        self._page_indexes = pages
        self._preview_valid = False
        count = len(pages)
        has_printer = bool(self.printer_combo.count())
        if has_printer:
            label = "1 página pronta para imprimir." if count == 1 else f"{count} páginas prontas."
            self._set_validation(label, state="ready")
        else:
            self._set_validation("Nenhuma impressora está instalada.", state="error")
        self.print_button.setEnabled(has_printer)
        self.preview.updatePreview()

    @Slot(str)
    def _printer_changed(self, name: str) -> None:
        if name:
            self._printer.setPrinterName(name)
        self._sync_printer_capabilities()
        self._settings_changed()

    def _sync_printer_capabilities(self) -> None:
        name = self.printer_combo.currentText()
        info = self._printer_infos.get(name)
        self.duplex_combo.blockSignals(True)
        self.duplex_combo.clear()
        modes = (
            info.supportedDuplexModes() if info is not None else [QPrinter.DuplexMode.DuplexNone]
        )
        labels = {
            QPrinter.DuplexMode.DuplexNone: "Somente frente",
            QPrinter.DuplexMode.DuplexAuto: "Automático",
            QPrinter.DuplexMode.DuplexLongSide: "Virar na borda longa",
            QPrinter.DuplexMode.DuplexShortSide: "Virar na borda curta",
        }
        for mode in modes:
            self.duplex_combo.addItem(labels.get(mode, "Automático"), mode)
        if not self.duplex_combo.count():
            self.duplex_combo.addItem("Somente frente", QPrinter.DuplexMode.DuplexNone)
        self.duplex_combo.setEnabled(self.duplex_combo.count() > 1)
        self.duplex_combo.blockSignals(False)

        supported_colors = (
            info.supportedColorModes()
            if info is not None
            else [QPrinter.ColorMode.Color, QPrinter.ColorMode.GrayScale]
        )
        first_supported_index = -1
        for index in range(self.color_combo.count()):
            item = self.color_combo.model().item(index)
            supported = self.color_combo.itemData(index) in supported_colors
            if item is not None:
                item.setEnabled(supported)
            if supported and first_supported_index < 0:
                first_supported_index = index
        if first_supported_index >= 0 and self.color_combo.currentData() not in supported_colors:
            self.color_combo.setCurrentIndex(first_supported_index)

    def _apply_printer_settings(self) -> None:
        orientation = self.orientation_combo.currentData()
        if orientation is not None:
            self._printer.setPageOrientation(orientation)
        self._printer.setCopyCount(self.copies_spin.value())
        color_mode = self.color_combo.currentData()
        if color_mode is not None:
            self._printer.setColorMode(color_mode)
        duplex_mode = self.duplex_combo.currentData()
        if duplex_mode is not None:
            self._printer.setDuplex(duplex_mode)

    def _selected_page_indexes(self) -> tuple[int, ...]:
        mode = str(self.pages_combo.currentData())
        return self.page_indexes_for(
            mode,
            page_count=self._page_count,
            current_page=self._current_document_page,
            selected_pages=self._selected_pages,
            expression=self.range_field.text(),
        )

    @staticmethod
    def page_indexes_for(
        mode: str,
        *,
        page_count: int,
        current_page: int,
        selected_pages: tuple[int, ...],
        expression: str = "",
    ) -> tuple[int, ...]:
        if mode == "current":
            return (max(0, min(current_page, page_count - 1)),)
        if mode == "selection":
            pages = tuple(sorted({page for page in selected_pages if 0 <= page < page_count}))
            if not pages:
                raise ValueError("Nenhuma página está selecionada.")
            return pages
        if mode == "range":
            groups = parse_page_ranges(expression, page_count)
            return tuple(page for group in groups for page in group)
        return tuple(range(page_count))

    @Slot(QPrinter)
    def _paint_preview(self, printer: QPrinter) -> None:
        try:
            self._print_service.print_pdf(
                self._snapshot,
                printer,
                page_indexes=self._page_indexes,
            )
        except Exception:  # noqa: BLE001 - a UI exibe somente uma falha sanitizada
            self._preview_valid = False
            self._set_validation("Não foi possível gerar a visualização.", state="error")
            self.print_button.setEnabled(False)
            return
        self._preview_valid = True

    @Slot()
    def _sync_preview_navigation(self) -> None:
        current = max(1, self.preview.currentPage())
        total = max(1, self.preview.pageCount())
        self.page_label.setText(f"Página {current} de {total}")
        self.previous_button.setEnabled(current > 1)
        self.next_button.setEnabled(current < total)

    @Slot()
    def _accept_print(self) -> None:
        self._settings_changed()
        if not self._preview_valid or not self._page_indexes:
            return
        self.accept()

    def _set_validation(self, text: str, *, state: str) -> None:
        self.validation_label.setText(text)
        self.validation_label.setProperty("state", state)
        self.validation_label.style().unpolish(self.validation_label)
        self.validation_label.style().polish(self.validation_label)

    @staticmethod
    def _label(text: str, parent: QWidget) -> QLabel:
        label = QLabel(text, parent)
        label.setObjectName("dialogSectionTitle")
        return label

    @staticmethod
    def _combo(parent: QWidget, accessible_name: str) -> QComboBox:
        combo = QComboBox(parent)
        combo.setAccessibleName(accessible_name)
        return combo

    @staticmethod
    def _tool_button(icon_name: str, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName("printPreviewToolButton")
        button.setIcon(action_icon(icon_name))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setFixedSize(34, 32)
        return button
