from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QAbstractSpinBox, QSpinBox, QToolButton


class StepSpinBox(QSpinBox):
    """Spin box with explicit plus and minus step buttons."""

    _BUTTON_WIDTH = 22
    _BUTTON_MARGIN = 2

    def __init__(self, parent=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.setProperty("hasStepButtons", True)

        self._increase_button = self._make_step_button("+", "Aumentar valor")
        self._decrease_button = self._make_step_button("-", "Diminuir valor")
        self._increase_button.clicked.connect(lambda: self.stepBy(1))
        self._decrease_button.clicked.connect(lambda: self.stepBy(-1))
        self.valueChanged.connect(lambda _value: self._sync_buttons())

        if self.lineEdit() is not None:
            self.lineEdit().setTextMargins(0, 0, self._BUTTON_WIDTH + 5, 0)

        self._sync_buttons()

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        hint.setWidth(hint.width() + self._BUTTON_WIDTH + 4)
        return hint

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        hint.setWidth(hint.width() + self._BUTTON_WIDTH + 4)
        return hint

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._layout_buttons()

    def setRange(self, minimum: int, maximum: int) -> None:  # noqa: N802
        super().setRange(minimum, maximum)
        self._sync_buttons()

    def setMinimum(self, minimum: int) -> None:  # noqa: N802
        super().setMinimum(minimum)
        self._sync_buttons()

    def setMaximum(self, maximum: int) -> None:  # noqa: N802
        super().setMaximum(maximum)
        self._sync_buttons()

    def setEnabled(self, enabled: bool) -> None:  # noqa: N802
        super().setEnabled(enabled)
        self._sync_buttons()

    def _make_step_button(self, text: str, accessible_name: str) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName("spinStepButton")
        button.setText(text)
        button.setAccessibleName(accessible_name)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setAutoRepeat(True)
        button.setAutoRepeatDelay(350)
        button.setAutoRepeatInterval(75)
        return button

    def _layout_buttons(self) -> None:
        rect = self.rect().adjusted(
            0,
            self._BUTTON_MARGIN,
            -self._BUTTON_MARGIN,
            -self._BUTTON_MARGIN,
        )
        button_height = max(12, rect.height() // 2)
        x = rect.right() - self._BUTTON_WIDTH + 1
        self._increase_button.setGeometry(x, rect.top(), self._BUTTON_WIDTH, button_height)
        self._decrease_button.setGeometry(
            x,
            rect.top() + button_height,
            self._BUTTON_WIDTH,
            rect.height() - button_height,
        )

    def _sync_buttons(self) -> None:
        enabled = self.isEnabled()
        self._increase_button.setEnabled(enabled and self.value() < self.maximum())
        self._decrease_button.setEnabled(enabled and self.value() > self.minimum())
