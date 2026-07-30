from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, QSize
from PySide6.QtGui import QImage
from PySide6.QtTest import QSignalSpy

from hefe_pdf.services.thumbnail_service import ThumbnailService
from hefe_pdf.ui.widgets.thumbnail_list import ThumbnailList


def test_thumbnail_list_supports_programmatic_multiple_selection(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3", "4"], page_ids=[10, 20, 30, 40])

    thumbnails.set_selected_pages({1, 3}, current_page=1)

    assert thumbnails.selected_page_indices() == [1, 3]
    assert thumbnails.selected_page_ids() == {20, 40}
    assert thumbnails.currentRow() == 1


def test_set_current_page_preserves_multiple_selection(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3", "4"])
    thumbnails.set_selected_pages({1, 3}, current_page=1)

    thumbnails.set_current_page(2)

    assert thumbnails.currentRow() == 2
    assert thumbnails.selected_page_indices() == [1, 3]


def test_thumbnail_text_distinguishes_current_and_selected_pages(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3"])

    thumbnails.set_selected_pages({0, 2}, current_page=1)

    assert thumbnails.item(0).text().startswith("✓")  # type: ignore[union-attr]
    assert thumbnails.item(1).text().startswith("●")  # type: ignore[union-attr]
    assert thumbnails.item(2).text().startswith("✓")  # type: ignore[union-attr]
    assert "selecionada" in thumbnails.item(0).toolTip()  # type: ignore[union-attr]
    assert "atual" in thumbnails.item(1).toolTip()  # type: ignore[union-attr]


def test_set_pages_restores_stable_ids_selection_and_current_page(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)

    thumbnails.set_pages(
        ["3", "1", "4", "2"],
        page_ids=[30, 10, 40, 20],
        selected_pages={0, 2},
        current_page=2,
    )

    assert thumbnails.page_ids_in_order() == [30, 10, 40, 20]
    assert thumbnails.selected_page_indices() == [0, 2]
    assert thumbnails.selected_page_ids() == {30, 40}
    assert thumbnails.currentRow() == 2


def test_thumbnail_list_emits_logical_selection(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3"], page_ids=[100, 200, 300])
    spy = QSignalSpy(thumbnails.selection_changed)

    second_item = thumbnails.item(1)
    assert second_item is not None
    with qtbot.waitSignal(thumbnails.selection_changed) as blocker:
        second_item.setSelected(True)

    assert spy.count() == 1
    assert blocker.args == [{0, 1}]
    assert thumbnails.selected_page_ids() == {100, 200}


def test_thumbnail_list_calculates_drop_order_by_target_row() -> None:
    page_ids = [10, 20, 30, 40]

    assert ThumbnailList._reordered_page_ids(page_ids, [1], 4) == [10, 30, 40, 20]
    assert ThumbnailList._reordered_page_ids(page_ids, [3], 0) == [40, 10, 20, 30]
    assert ThumbnailList._reordered_page_ids(page_ids, [1, 2], 4) == [10, 40, 20, 30]


def test_thumbnail_list_applies_manual_page_order_and_preserves_selection(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3", "4"], page_ids=[10, 20, 30, 40])
    thumbnails.set_selected_pages({1}, current_page=1)

    with QSignalBlocker(thumbnails):
        thumbnails._apply_page_id_order([10, 30, 40, 20], {20})

    assert thumbnails.page_ids_in_order() == [10, 30, 40, 20]
    assert thumbnails.selected_page_indices() == [3]
    assert thumbnails.selected_page_ids() == {20}
    assert thumbnails.currentRow() == 3


def test_thumbnail_list_finishes_manual_drag_and_emits_new_order(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3", "4"], page_ids=[10, 20, 30, 40])
    thumbnails.set_selected_pages({1}, current_page=1)
    spy = QSignalSpy(thumbnails.order_changed)

    thumbnails._capture_drag_source()
    thumbnails._manual_dragging = True
    item = thumbnails.item(3)
    assert item is not None
    thumbnails._finish_manual_reorder(thumbnails.visualItemRect(item).bottomLeft())
    qtbot.waitUntil(lambda: spy.count() == 1)

    assert thumbnails.page_ids_in_order() == [10, 30, 40, 20]
    assert thumbnails.selected_page_ids() == {20}
    assert spy.at(0) == [[10, 30, 40, 20], {20}]


def test_thumbnail_list_previews_manual_reorder_while_dragging(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.set_pages(["1", "2", "3", "4"], page_ids=[10, 20, 30, 40])
    thumbnails.set_selected_pages({3}, current_page=3)

    thumbnails._capture_drag_source()
    item = thumbnails.item(0)
    assert item is not None
    changed = thumbnails._preview_manual_reorder(thumbnails.visualItemRect(item).topLeft())

    assert changed
    assert thumbnails.page_ids_in_order() == [40, 10, 20, 30]
    assert thumbnails.selected_page_indices() == [0]
    assert thumbnails._dragged_rows == [0]


def test_thumbnail_list_drag_preview_marks_gap_and_restores(qtbot) -> None:  # type: ignore[no-untyped-def]
    thumbnails = ThumbnailList()
    qtbot.addWidget(thumbnails)
    thumbnails.resize(220, 520)
    thumbnails.show()
    thumbnails.set_pages(["1", "2", "3"], page_ids=[10, 20, 30])
    thumbnails.set_selected_pages({1}, current_page=1)
    item = thumbnails.item(1)
    assert item is not None

    thumbnails._capture_drag_source()
    thumbnails._update_drag_preview(thumbnails.visualItemRect(item).center())

    assert thumbnails._drag_preview_label is not None
    assert thumbnails.item(1).text() == "Solte aqui"  # type: ignore[union-attr]

    thumbnails._clear_drag_source()

    assert thumbnails._drag_preview_label is None
    assert "Página 2" in thumbnails.item(1).text()  # type: ignore[union-attr]


def test_thumbnail_service_ignores_response_from_generation_before_reset(qtbot) -> None:  # type: ignore[no-untyped-def]
    service = ThumbnailService()
    ready_spy = QSignalSpy(service.thumbnail_ready)
    failed_spy = QSignalSpy(service.thumbnail_failed)
    stale_generation = service._generation

    service.reset()
    request_id = 73
    service._pending_by_request[request_id] = 2
    service._pending_pages.add(2)
    image = QImage(8, 8, QImage.Format.Format_ARGB32)
    image.fill(0xFFFFFFFF)

    service._on_page_rendered(
        stale_generation,
        2,
        QSize(8, 8),
        image,
        object(),
        request_id,
    )

    assert ready_spy.count() == 0
    assert failed_spy.count() == 0
    assert request_id in service._pending_by_request
    assert 2 in service._pending_pages
    assert service._cache == {}

    service._on_page_rendered(
        service._generation,
        2,
        QSize(8, 8),
        image,
        object(),
        request_id,
    )

    assert ready_spy.count() == 1
    assert failed_spy.count() == 0
    assert request_id not in service._pending_by_request
    assert 2 not in service._pending_pages
    assert list(service._cache) == [2]
