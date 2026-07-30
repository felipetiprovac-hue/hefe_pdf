from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QObject, QSize, Signal
from PySide6.QtGui import QImage
from PySide6.QtPdf import QPdfDocument, QPdfPageRenderer

from hefe_pdf.config import (
    THUMBNAIL_CACHE_BYTES,
    THUMBNAIL_CACHE_ITEMS,
    THUMBNAIL_MAX_HEIGHT,
    THUMBNAIL_MAX_WIDTH,
)


class ThumbnailService(QObject):
    """Asynchronously render visible thumbnails with a bounded in-memory cache."""

    thumbnail_ready = Signal(int, QImage)
    thumbnail_failed = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._document: QPdfDocument | None = None
        self._generation = 0
        self._renderer = self._create_renderer()
        self._cache: OrderedDict[int, QImage] = OrderedDict()
        self._cache_bytes = 0
        self._pending_by_request: dict[int, int] = {}
        self._pending_pages: set[int] = set()

    def set_document(self, document: QPdfDocument) -> None:
        self.reset()
        self._document = document
        self._renderer.setDocument(document)

    def reset(self) -> None:
        old_renderer = self._renderer
        old_renderer.setDocument(None)
        old_renderer.deleteLater()
        self._generation += 1
        self._renderer = self._create_renderer()
        self._document = None
        self._cache.clear()
        self._cache_bytes = 0
        self._pending_by_request.clear()
        self._pending_pages.clear()

    def request_pages(self, pages: list[int] | range) -> None:
        for page in pages:
            self.request_page(page)

    def request_page(self, page: int) -> None:
        document = self._document
        if document is None or document.status() != QPdfDocument.Status.Ready:
            return
        if not 0 <= page < document.pageCount():
            return

        cached = self._cache.get(page)
        if cached is not None:
            self._cache.move_to_end(page)
            self.thumbnail_ready.emit(page, cached)
            return
        if page in self._pending_pages:
            return

        target_size = self._target_size(document, page)
        request_id = self._renderer.requestPage(page, target_size)
        self._pending_by_request[request_id] = page
        self._pending_pages.add(page)

    def _on_page_rendered(
        self,
        generation: int,
        page_number: int,
        _image_size: QSize,
        image: QImage,
        _options: object,
        request_id: int,
    ) -> None:
        if generation != self._generation:
            return
        expected_page = self._pending_by_request.pop(request_id, None)
        if expected_page is None:
            return
        self._pending_pages.discard(expected_page)
        if page_number != expected_page or image.isNull():
            self.thumbnail_failed.emit(expected_page)
            return

        stored = image.copy()
        self._cache[page_number] = stored
        self._cache.move_to_end(page_number)
        self._cache_bytes += stored.sizeInBytes()
        self._trim_cache()
        self.thumbnail_ready.emit(page_number, stored)

    def _create_renderer(self) -> QPdfPageRenderer:
        generation = self._generation
        renderer = QPdfPageRenderer(self)
        renderer.setRenderMode(QPdfPageRenderer.RenderMode.MultiThreaded)
        renderer.pageRendered.connect(
            lambda page, size, image, options, request_id, token=generation: self._on_page_rendered(
                token,
                page,
                size,
                image,
                options,
                request_id,
            )
        )
        return renderer

    def _trim_cache(self) -> None:
        while self._cache and (
            len(self._cache) > THUMBNAIL_CACHE_ITEMS or self._cache_bytes > THUMBNAIL_CACHE_BYTES
        ):
            _, image = self._cache.popitem(last=False)
            self._cache_bytes -= image.sizeInBytes()

    @staticmethod
    def _target_size(document: QPdfDocument, page: int) -> QSize:
        point_size = document.pagePointSize(page)
        if point_size.isEmpty():
            return QSize(THUMBNAIL_MAX_WIDTH, THUMBNAIL_MAX_HEIGHT)

        scale = min(
            THUMBNAIL_MAX_WIDTH / point_size.width(),
            THUMBNAIL_MAX_HEIGHT / point_size.height(),
        )
        return QSize(
            max(1, round(point_size.width() * scale)),
            max(1, round(point_size.height() * scale)),
        )
