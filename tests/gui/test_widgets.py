from __future__ import annotations

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QImage
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QToolButton

import hefe_pdf.services.thumbnail_service as thumbnail_module
from hefe_pdf.config import ZOOM_MAX
from hefe_pdf.resources.icons import application_icon, brand_logo_pixmap
from hefe_pdf.services.thumbnail_service import ThumbnailService
from hefe_pdf.ui.widgets import StepSpinBox
from hefe_pdf.ui.widgets.thumbnail_list import ThumbnailList
from hefe_pdf.ui.widgets.zoom_selector import ZoomSelector


def test_zoom_selector_parses_percent_and_clamps(qtbot) -> None:  # type: ignore[no-untyped-def]
    selector = ZoomSelector()
    qtbot.addWidget(selector)
    spy = QSignalSpy(selector.zoom_factor_requested)

    selector.setEditText("150,5%")
    selector.lineEdit().editingFinished.emit()  # type: ignore[union-attr]
    selector.setEditText("99999%")
    selector.lineEdit().editingFinished.emit()  # type: ignore[union-attr]

    assert spy.count() == 2
    assert spy.at(0)[0] == pytest.approx(1.505)
    assert spy.at(1)[0] == ZOOM_MAX


def test_brand_assets_load_as_pixmaps(qtbot) -> None:  # type: ignore[no-untyped-def]
    del qtbot

    logo = brand_logo_pixmap(314, 138)
    icon = application_icon()

    assert not logo.isNull()
    assert logo.width() <= 314
    assert logo.height() <= 138
    assert not icon.pixmap(64, 64).isNull()


def test_zoom_selector_ignores_invalid_text(qtbot) -> None:  # type: ignore[no-untyped-def]
    selector = ZoomSelector()
    qtbot.addWidget(selector)
    spy = QSignalSpy(selector.zoom_factor_requested)

    selector.setEditText("zoom")
    selector.lineEdit().editingFinished.emit()  # type: ignore[union-attr]

    assert spy.count() == 0


def test_step_spin_box_uses_plus_and_minus_buttons(qtbot) -> None:  # type: ignore[no-untyped-def]
    spin = StepSpinBox()
    qtbot.addWidget(spin)
    spin.setRange(1, 3)
    spin.setValue(2)
    spin.show()

    buttons = {
        button.text(): button
        for button in spin.findChildren(QToolButton)
        if button.objectName() == "spinStepButton"
    }

    assert set(buttons) == {"+", "-"}

    qtbot.mouseClick(buttons["+"], Qt.MouseButton.LeftButton)
    assert spin.value() == 3
    assert not buttons["+"].isEnabled()

    qtbot.mouseClick(buttons["-"], Qt.MouseButton.LeftButton)
    assert spin.value() == 2


def test_thumbnail_cache_is_limited_by_item_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(thumbnail_module, "THUMBNAIL_CACHE_ITEMS", 2)
    monkeypatch.setattr(thumbnail_module, "THUMBNAIL_CACHE_BYTES", 1024 * 1024)
    service = ThumbnailService()

    for page in range(3):
        image = QImage(8, 8, QImage.Format.Format_ARGB32)
        image.fill(page)
        service._cache[page] = image
        service._cache_bytes += image.sizeInBytes()

    service._trim_cache()

    assert list(service._cache) == [1, 2]
    assert service._cache_bytes == sum(image.sizeInBytes() for image in service._cache.values())


def test_selected_thumbnail_icon_keeps_document_colors(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1"])
    image = QImage(80, 100, QImage.Format.Format_ARGB32)
    image.fill(QColor("#FFFFFF"))

    thumbnails.set_thumbnail(0, image)

    item = thumbnails.item(0)
    assert item is not None
    icon = item.icon()
    size = QSize(136, 184)
    normal = icon.pixmap(size, QIcon.Mode.Normal).toImage()
    selected = icon.pixmap(size, QIcon.Mode.Selected).toImage()
    center = normal.rect().center()
    assert normal.pixelColor(center) == QColor("#FFFFFF")
    assert selected.pixelColor(center) == normal.pixelColor(center)
