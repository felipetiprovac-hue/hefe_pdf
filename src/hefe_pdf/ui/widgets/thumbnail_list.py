from __future__ import annotations

from PySide6.QtCore import (
    QItemSelectionModel,
    QPoint,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QIcon,
    QImage,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QResizeEvent,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
)

from hefe_pdf.config import THUMBNAIL_MAX_HEIGHT, THUMBNAIL_MAX_WIDTH
from hefe_pdf.resources.styles.theme import COLORS


class ThumbnailList(QListWidget):
    page_activated = Signal(int)
    selection_changed = Signal(object)
    order_changed = Signal(object, object)
    visible_pages_changed = Signal(object)

    def __init__(self, parent=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        self.setObjectName("thumbnailList")
        self.setAccessibleName("Miniaturas das páginas")
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setViewMode(QListView.ViewMode.IconMode)
        self.setFlow(QListView.Flow.TopToBottom)
        self.setWrapping(False)
        self.setMovement(QListView.Movement.Snap)
        self.setResizeMode(QListView.ResizeMode.Adjust)
        self.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.setDropIndicatorShown(False)
        self.setIconSize(QSize(THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT))
        self.setGridSize(QSize(174, 222))
        self.setSpacing(2)

        self._placeholder = self._create_placeholder()
        self._marked_current_page = -1
        self._marked_selected_pages: set[int] = set()
        self._reordering_enabled = False
        self._dragged_page_ids: set[int] = set()
        self._dragged_rows: list[int] = []
        self._drag_initial_order: list[int] = []
        self._drag_start = QPoint()
        self._manual_dragging = False
        self._drag_preview_label: QLabel | None = None
        self._drag_preview_offset = QPoint()
        self._drag_reserved_icons: dict[int, QIcon] = {}
        self.currentRowChanged.connect(self._emit_page_activated)
        self.itemSelectionChanged.connect(self._emit_selection_changed)
        self.verticalScrollBar().valueChanged.connect(self._schedule_visible_pages)
        self.verticalScrollBar().rangeChanged.connect(self._schedule_visible_pages)

    def set_pages(
        self,
        labels: list[str],
        page_ids: list[int] | None = None,
        *,
        selected_pages: set[int] | None = None,
        current_page: int = 0,
    ) -> None:
        stable_ids = list(range(len(labels))) if page_ids is None else list(page_ids)
        if len(stable_ids) != len(labels) or len(set(stable_ids)) != len(stable_ids):
            raise ValueError("Cada miniatura deve ter um identificador de pagina unico.")

        with QSignalBlocker(self):
            self._clear_drag_source()
            self.clear()
            self._marked_current_page = -1
            self._marked_selected_pages.clear()
            for page_id, label in zip(stable_ids, labels, strict=True):
                item = QListWidgetItem(
                    self._icon_without_tint(self._placeholder),
                    f"Página {label}",
                )
                item.setData(Qt.ItemDataRole.UserRole, page_id)
                item.setData(Qt.ItemDataRole.UserRole + 1, label)
                item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
                item.setToolTip(f"Ir para a página {label}")
                item.setSizeHint(QSize(174, 218))
                self.addItem(item)
            if labels:
                selection = {0} if selected_pages is None else set(selected_pages)
                self._set_selected_pages(selection, current_page=current_page)
                self._refresh_selection_markers()
                self._set_current_marker(current_page)
        self._schedule_visible_pages()

    def clear_pages(self) -> None:
        self._clear_drag_source()
        self._marked_current_page = -1
        self._marked_selected_pages.clear()
        self.clear()

    def set_thumbnail(self, page: int, image: QImage) -> None:
        item = self.item(page)
        if item is None or image.isNull():
            return

        canvas = QPixmap(THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT)
        canvas.fill(QColor("#FFFFFF"))
        pixmap = QPixmap.fromImage(image)
        x = (canvas.width() - pixmap.width()) // 2
        y = (canvas.height() - pixmap.height()) // 2
        painter = QPainter(canvas)
        painter.drawPixmap(x, y, pixmap)
        painter.setPen(QPen(QColor(COLORS["border"]), 1))
        painter.drawRect(canvas.rect().adjusted(0, 0, -1, -1))
        painter.end()
        item.setIcon(self._icon_without_tint(canvas))

    def set_current_page(self, page: int) -> None:
        if not 0 <= page < self.count():
            return
        with QSignalBlocker(self):
            selection_model = self.selectionModel()
            index = self.model().index(page, 0)
            selection_model.setCurrentIndex(
                index,
                QItemSelectionModel.SelectionFlag.NoUpdate,
            )
            self._set_current_marker(page)
        item = self.item(page)
        if item is not None:
            self.scrollToItem(item, QAbstractItemView.ScrollHint.EnsureVisible)
        self._schedule_visible_pages()

    def set_selected_pages(
        self,
        pages: set[int],
        *,
        current_page: int | None = None,
    ) -> None:
        with QSignalBlocker(self):
            self._set_selected_pages(pages, current_page=current_page)
            self._refresh_selection_markers()
            if current_page is not None:
                self._set_current_marker(current_page)
        self._schedule_visible_pages()

    def selected_page_indices(self) -> list[int]:
        return sorted(self.row(item) for item in self.selectedItems())

    def selected_page_ids(self) -> set[int]:
        return {int(item.data(Qt.ItemDataRole.UserRole)) for item in self.selectedItems()}

    def page_ids_in_order(self) -> list[int]:
        return [
            int(self.item(row).data(Qt.ItemDataRole.UserRole))
            for row in range(self.count())
            if self.item(row) is not None
        ]

    def apply_page_id_order(self, page_ids: list[int], selected_ids: set[int]) -> None:
        self._apply_page_id_order(page_ids, selected_ids)

    def set_reordering_enabled(self, enabled: bool) -> None:
        self._reordering_enabled = enabled

    def visible_pages(self, preload: int = 2) -> list[int]:
        if self.count() == 0:
            return []

        viewport = self.viewport()
        x = max(1, viewport.width() // 2)
        top_item = self.itemAt(QPoint(x, 1))
        bottom_item = self.itemAt(QPoint(x, max(1, viewport.height() - 2)))
        top = self.row(top_item) if top_item is not None else max(0, self.currentRow())
        bottom = self.row(bottom_item) if bottom_item is not None else top
        if bottom < top:
            bottom = top
        return list(range(max(0, top - preload), min(self.count(), bottom + preload + 1)))

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._schedule_visible_pages()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        self._schedule_visible_pages()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        super().mousePressEvent(event)
        if self._reordering_enabled and event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
            self._manual_dragging = False
            self._capture_drag_source()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if (
            self._reordering_enabled
            and event.buttons() & Qt.MouseButton.LeftButton
            and self._dragged_rows
        ):
            distance = (event.position().toPoint() - self._drag_start).manhattanLength()
            if distance >= 6:
                self._manual_dragging = True
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self._auto_scroll_while_dragging(event.position().toPoint())
                self._update_drag_preview(event.position().toPoint())
                self._preview_manual_reorder(event.position().toPoint())
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override
        if (
            self._reordering_enabled
            and event.button() == Qt.MouseButton.LeftButton
            and self._manual_dragging
        ):
            self._finish_manual_reorder(event.position().toPoint())
            self.unsetCursor()
            event.accept()
            return
        self._clear_drag_source()
        self.unsetCursor()
        super().mouseReleaseEvent(event)

    def _finish_manual_reorder(self, position: QPoint) -> None:
        self._preview_manual_reorder(position)
        final_order = self.page_ids_in_order()
        selected_ids = set(self._dragged_page_ids) or self.selected_page_ids()
        initial_order = list(self._drag_initial_order)
        self._clear_drag_source()
        if not initial_order or final_order == initial_order:
            return

        self._schedule_visible_pages()
        QTimer.singleShot(
            0,
            lambda order=final_order, selected=selected_ids: self.order_changed.emit(
                order,
                selected,
            ),
        )

    def _preview_manual_reorder(self, position: QPoint) -> bool:
        before_order = self.page_ids_in_order()
        selected_ids = set(self._dragged_page_ids) or self.selected_page_ids()
        selected_rows = list(self._dragged_rows) or sorted(
            self.row(item) for item in self.selectedItems()
        )
        if not selected_rows and self.currentRow() >= 0:
            selected_rows = [self.currentRow()]
            current_item = self.currentItem()
            if current_item is not None:
                selected_ids = {int(current_item.data(Qt.ItemDataRole.UserRole))}

        target_row = self._drop_target_row(position)
        after_order = self._reordered_page_ids(before_order, selected_rows, target_row)
        if after_order == before_order:
            return False

        with QSignalBlocker(self):
            self._apply_page_id_order(after_order, selected_ids)
        if (
            len(after_order) != len(before_order)
            or set(after_order) != set(before_order)
            or len(set(after_order)) != len(after_order)
        ):
            return False

        self._dragged_rows = self._rows_for_page_ids(selected_ids)
        self._apply_drag_reservation_markers(selected_ids)
        self._schedule_visible_pages()
        return True

    def _capture_drag_source(self) -> None:
        self._dragged_rows = sorted(self.row(item) for item in self.selectedItems())
        self._dragged_page_ids = self.selected_page_ids()
        self._drag_initial_order = self.page_ids_in_order()
        if self._dragged_rows or self.currentRow() < 0:
            return

        current_item = self.currentItem()
        if current_item is None:
            return
        self._dragged_rows = [self.currentRow()]
        self._dragged_page_ids = {int(current_item.data(Qt.ItemDataRole.UserRole))}

    def _clear_drag_source(self) -> None:
        self._dragged_page_ids.clear()
        self._dragged_rows.clear()
        self._drag_initial_order.clear()
        self._drag_start = QPoint()
        self._manual_dragging = False
        self._restore_drag_reservations()
        self._hide_drag_preview()

    def _update_drag_preview(self, position: QPoint) -> None:
        if self._drag_preview_label is None:
            self._show_drag_preview(position)
        if self._drag_preview_label is None:
            return
        self._drag_preview_label.move(position - self._drag_preview_offset)
        self._drag_preview_label.raise_()

    def _show_drag_preview(self, position: QPoint) -> None:
        if not self._dragged_rows:
            return

        item = self.item(self._dragged_rows[0])
        if item is None:
            return
        rect = self.visualItemRect(item)
        if not rect.isValid():
            return

        source = self.viewport().grab(rect)
        if source.isNull():
            return

        preview = QPixmap(source.size())
        preview.fill(Qt.GlobalColor.transparent)
        painter = QPainter(preview)
        painter.setOpacity(0.92)
        painter.drawPixmap(0, 0, source)
        painter.setOpacity(1.0)
        painter.setPen(QPen(QColor(COLORS["primary"]), 2))
        painter.drawRoundedRect(preview.rect().adjusted(1, 1, -2, -2), 10, 10)
        painter.end()

        self._drag_preview_label = QLabel(self.viewport())
        self._drag_preview_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._drag_preview_label.setPixmap(preview)
        self._drag_preview_label.resize(preview.size())
        self._drag_preview_offset = position - rect.topLeft()
        self._drag_preview_label.move(position - self._drag_preview_offset)
        self._drag_preview_label.show()
        self._drag_preview_label.raise_()
        self._reserve_dragged_items()

    def _hide_drag_preview(self) -> None:
        if self._drag_preview_label is None:
            return
        self._drag_preview_label.hide()
        self._drag_preview_label.deleteLater()
        self._drag_preview_label = None
        self._drag_preview_offset = QPoint()

    def _reserve_dragged_items(self) -> None:
        if self._drag_reserved_icons:
            return

        for row in self._dragged_rows:
            item = self.item(row)
            if item is None:
                continue
            page_id = int(item.data(Qt.ItemDataRole.UserRole))
            self._drag_reserved_icons[page_id] = item.icon()
        self._apply_drag_reservation_markers(set(self._drag_reserved_icons))

    def _apply_drag_reservation_markers(self, page_ids: set[int]) -> None:
        if not self._drag_reserved_icons:
            return

        gap_icon = self._icon_without_tint(self._create_drag_gap_pixmap())
        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            page_id = int(item.data(Qt.ItemDataRole.UserRole))
            if page_id not in page_ids:
                continue
            item.setIcon(gap_icon)
            item.setText("Solte aqui")
            item.setToolTip("Espaço aberto para reposicionar a página")

    def _restore_drag_reservations(self) -> None:
        if not self._drag_reserved_icons:
            return

        for row in range(self.count()):
            item = self.item(row)
            if item is None:
                continue
            page_id = int(item.data(Qt.ItemDataRole.UserRole))
            icon = self._drag_reserved_icons.get(page_id)
            if icon is None:
                continue
            item.setIcon(icon)
            self._refresh_item_marker(row)
        self._drag_reserved_icons.clear()

    def _rows_for_page_ids(self, page_ids: set[int]) -> list[int]:
        return [
            row
            for row in range(self.count())
            if self.item(row) is not None
            and int(self.item(row).data(Qt.ItemDataRole.UserRole)) in page_ids
        ]

    def _auto_scroll_while_dragging(self, position: QPoint) -> None:
        scrollbar = self.verticalScrollBar()
        if not scrollbar.isVisible():
            return
        margin = 34
        step = max(8, self.gridSize().height() // 8)
        if position.y() < margin:
            scrollbar.setValue(scrollbar.value() - step)
        elif position.y() > self.viewport().height() - margin:
            scrollbar.setValue(scrollbar.value() + step)

    def _drop_target_row(self, position: QPoint) -> int:
        if self.count() == 0:
            return 0

        item = self.itemAt(position)
        if item is not None:
            row = self.row(item)
            rect = self.visualItemRect(item)
            return row if position.y() < rect.center().y() else row + 1

        for row in range(self.count()):
            candidate = self.item(row)
            if candidate is None:
                continue
            if position.y() < self.visualItemRect(candidate).center().y():
                return row
        return self.count()

    def _apply_page_id_order(self, page_ids: list[int], selected_ids: set[int]) -> None:
        current_item = self.currentItem()
        current_id = (
            int(current_item.data(Qt.ItemDataRole.UserRole))
            if current_item is not None
            else next(iter(selected_ids), -1)
        )
        items_by_id: dict[int, QListWidgetItem] = {}
        while self.count():
            item = self.takeItem(0)
            if item is not None:
                items_by_id[int(item.data(Qt.ItemDataRole.UserRole))] = item

        for page_id in page_ids:
            self.addItem(items_by_id[page_id])

        selected_pages = {row for row, page_id in enumerate(page_ids) if page_id in selected_ids}
        current_page = page_ids.index(current_id) if current_id in page_ids else -1
        self._set_selected_pages(selected_pages, current_page=current_page)
        self._marked_current_page = current_page
        self._marked_selected_pages = selected_pages
        for row in range(self.count()):
            self._refresh_item_marker(row)

    @staticmethod
    def _reordered_page_ids(
        page_ids: list[int],
        selected_rows: list[int],
        target_row: int,
    ) -> list[int]:
        selected = sorted({row for row in selected_rows if 0 <= row < len(page_ids)})
        if not selected:
            return page_ids

        selected_set = set(selected)
        clamped_target = max(0, min(target_row, len(page_ids)))
        insertion_row = clamped_target - sum(row < clamped_target for row in selected)
        moving_ids = [page_ids[row] for row in selected]
        remaining_ids = [page_id for row, page_id in enumerate(page_ids) if row not in selected_set]
        return remaining_ids[:insertion_row] + moving_ids + remaining_ids[insertion_row:]

    def _emit_page_activated(self, page: int) -> None:
        if page >= 0:
            self._set_current_marker(page)
            self.page_activated.emit(page)

    def _emit_selection_changed(self) -> None:
        self._refresh_selection_markers()
        self.selection_changed.emit(set(self.selected_page_indices()))

    def _schedule_visible_pages(self, *_args: object) -> None:
        QTimer.singleShot(0, self._emit_visible_pages)

    def _emit_visible_pages(self) -> None:
        self.visible_pages_changed.emit(self.visible_pages())

    def _set_selected_pages(
        self,
        pages: set[int],
        *,
        current_page: int | None,
    ) -> None:
        normalized = {page for page in pages if 0 <= page < self.count()}
        selection_model = self.selectionModel()
        selection_model.clearSelection()
        for page in sorted(normalized):
            selection_model.select(
                self.model().index(page, 0),
                QItemSelectionModel.SelectionFlag.Select,
            )
        if current_page is None:
            current_page = min(normalized) if normalized else -1
        if 0 <= current_page < self.count():
            selection_model.setCurrentIndex(
                self.model().index(current_page, 0),
                QItemSelectionModel.SelectionFlag.NoUpdate,
            )

    def _set_current_marker(self, page: int) -> None:
        previous_page = self._marked_current_page
        self._marked_current_page = page if 0 <= page < self.count() else -1
        self._refresh_item_marker(previous_page)
        self._refresh_item_marker(self._marked_current_page)

    def _refresh_selection_markers(self) -> None:
        selected_pages = set(self.selected_page_indices())
        changed_pages = self._marked_selected_pages.symmetric_difference(selected_pages)
        self._marked_selected_pages = selected_pages
        for page in changed_pages:
            self._refresh_item_marker(page)

    def _refresh_item_marker(self, page: int) -> None:
        item = self.item(page)
        if item is None:
            return
        label = str(item.data(Qt.ItemDataRole.UserRole + 1))
        is_current = page == self._marked_current_page
        is_selected = page in self._marked_selected_pages
        if is_current and is_selected:
            item.setText(f"● ✓  Página {label}")
            item.setToolTip(f"Página atual e selecionada: {label}")
        elif is_current:
            item.setText(f"●  Página {label}")
            item.setToolTip(f"Página atual: {label}")
        elif is_selected:
            item.setText(f"✓  Página {label}")
            item.setToolTip(f"Página selecionada: {label}")
        else:
            item.setText(f"Página {label}")
            item.setToolTip(f"Ir para a página {label}")

    @staticmethod
    def _create_placeholder() -> QPixmap:
        pixmap = QPixmap(THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT)
        pixmap.fill(QColor("#FFFFFF"))
        painter = QPainter(pixmap)
        painter.setPen(QPen(QColor(COLORS["border"]), 1))
        painter.drawRect(pixmap.rect().adjusted(0, 0, -1, -1))
        painter.end()
        return pixmap

    @staticmethod
    def _create_drag_gap_pixmap() -> QPixmap:
        pixmap = QPixmap(THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT)
        pixmap.fill(QColor("#FFFFFF"))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill = QColor(COLORS["primary"])
        fill.setAlpha(24)
        pen = QPen(QColor(COLORS["primary"]), 2)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setBrush(QBrush(fill))
        painter.setPen(pen)
        painter.drawRoundedRect(pixmap.rect().adjusted(8, 8, -9, -9), 14, 14)
        painter.end()
        return pixmap

    @staticmethod
    def _icon_without_tint(pixmap: QPixmap) -> QIcon:
        icon = QIcon()
        for mode in (
            QIcon.Mode.Normal,
            QIcon.Mode.Disabled,
            QIcon.Mode.Active,
            QIcon.Mode.Selected,
        ):
            icon.addPixmap(pixmap, mode, QIcon.State.Off)
        return icon
