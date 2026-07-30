from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox

from hefe_pdf.config import ZOOM_MAX, ZOOM_MIN


class ZoomSelector(QComboBox):
    zoom_factor_requested = Signal(float)
    zoom_mode_requested = Signal(str)

    def __init__(self, parent=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.setAccessibleName("Controle de zoom")
        self.setToolTip("Alterar o nível de zoom")
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMinimumContentsLength(18)
        self.setMinimumWidth(150)
        self.setMaximumWidth(240)
        self._updating = False

        self.addItem("Ajustar à largura", "fit-width")
        self.addItem("Ajustar à página", "fit-page")
        for percent in (25, 50, 75, 100, 125, 150, 200, 300, 400):
            self.addItem(f"{percent}%", percent / 100.0)

        self.activated.connect(self._on_activated)
        line_edit = self.lineEdit()
        if line_edit is not None:
            line_edit.editingFinished.connect(self._on_editing_finished)

    def show_custom_factor(self, factor: float) -> None:
        self._updating = True
        self.setEditText(f"{round(factor * 100)}%")
        self._updating = False

    def show_mode(self, mode: str) -> None:
        index = self.findData(mode)
        if index < 0:
            return
        self._updating = True
        self.setCurrentIndex(index)
        self._updating = False

    def _on_activated(self, index: int) -> None:
        if self._updating:
            return
        value = self.itemData(index)
        if isinstance(value, str):
            self.zoom_mode_requested.emit(value)
        elif isinstance(value, (int, float)):
            self.zoom_factor_requested.emit(float(value))

    def _on_editing_finished(self) -> None:
        if self._updating:
            return
        text = self.currentText().strip().replace("%", "").replace(",", ".")
        try:
            factor = float(text) / 100.0
        except ValueError:
            return
        self.zoom_factor_requested.emit(min(ZOOM_MAX, max(ZOOM_MIN, factor)))
