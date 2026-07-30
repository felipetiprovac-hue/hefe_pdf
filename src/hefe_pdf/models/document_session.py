from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from uuid import uuid4

from hefe_pdf.config import SESSION_HISTORY_LIMIT
from hefe_pdf.models.page_state import DocumentState, SessionCheckpoint
from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    ShapeElementKind,
    TextBoxElement,
    VisualElement,
)

_HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-F]{6}$")


def _normalize_annotation_color(color: str) -> str:
    normalized = str(color).strip().upper()
    if not _HEX_COLOR_PATTERN.fullmatch(normalized):
        raise ValueError("Use uma cor no formato #RRGGBB.")
    return normalized


def _normalize_annotation_stroke_width(stroke_width: float) -> float:
    normalized = float(stroke_width)
    if not math.isfinite(normalized):
        raise ValueError("A espessura da marcacao deve ser um numero valido.")
    return max(0.5, min(normalized, 24.0))


@dataclass(slots=True)
class DocumentSession:
    """State of the active document, independent from Qt widgets and PDF engines."""

    source_path: Path | None = None
    display_name: str = ""
    source_page_count: int = 0
    is_dirty: bool = False
    page_order: list[int] = field(default_factory=list)
    rotations: dict[int, int] = field(default_factory=dict)
    selected_pages: set[int] = field(default_factory=set)
    text_boxes: list[TextBoxElement] = field(default_factory=list)
    images: list[ImageElement] = field(default_factory=list)
    shapes: list[ShapeElement] = field(default_factory=list)
    freehand: list[FreehandElement] = field(default_factory=list)
    visual_order: list[str] = field(default_factory=list)
    visual_clipboard: VisualElement | None = field(default=None, repr=False)
    undo_stack: list[DocumentState] = field(default_factory=list)
    redo_stack: list[DocumentState] = field(default_factory=list)
    save_destination: Path | None = None
    _saved_state: DocumentState | None = field(default=None, repr=False)

    @property
    def is_active(self) -> bool:
        return self.source_path is not None

    @property
    def page_count(self) -> int:
        return len(self.page_order)

    @property
    def is_identity(self) -> bool:
        return (
            self.page_order == list(range(self.source_page_count))
            and not self.rotations
            and not self.text_boxes
            and not self.images
            and not self.shapes
            and not self.freehand
        )

    @property
    def selected_source_pages(self) -> list[int]:
        return [self.page_order[index] for index in sorted(self.selected_pages)]

    def open_document(self, source_path: Path, page_count: int) -> None:
        if page_count < 1:
            raise ValueError("Um documento ativo deve ter pelo menos uma pagina.")

        source = Path(source_path)
        self.source_path = source
        self.display_name = source.name
        self.source_page_count = page_count
        self.page_order = list(range(page_count))
        self.rotations.clear()
        self.selected_pages = {0}
        self.text_boxes.clear()
        self.images.clear()
        self.shapes.clear()
        self.freehand.clear()
        self.visual_order.clear()
        self.visual_clipboard = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.save_destination = None
        self._saved_state = self._capture_state()
        self.is_dirty = False

    def close_document(self) -> None:
        self.source_path = None
        self.display_name = ""
        self.source_page_count = 0
        self.is_dirty = False
        self.page_order.clear()
        self.rotations.clear()
        self.selected_pages.clear()
        self.text_boxes.clear()
        self.images.clear()
        self.shapes.clear()
        self.freehand.clear()
        self.visual_order.clear()
        self.visual_clipboard = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.save_destination = None
        self._saved_state = None

    def select_page(self, page_index: int) -> None:
        self.select_pages({page_index})

    def select_pages(self, page_indices: set[int] | list[int] | tuple[int, ...]) -> None:
        normalized = {int(index) for index in page_indices}
        if any(not 0 <= index < self.page_count for index in normalized):
            raise IndexError("Indice de pagina fora do documento.")
        self.selected_pages = normalized

    def reorder_pages(
        self,
        new_order: list[int] | tuple[int, ...],
        *,
        selected_source_pages: set[int] | None = None,
    ) -> bool:
        self._require_active()
        normalized = [int(page) for page in new_order]
        if len(normalized) != self.page_count or set(normalized) != set(self.page_order):
            raise ValueError("A nova ordem deve conter exatamente as paginas atuais.")
        if len(set(normalized)) != len(normalized):
            raise ValueError("A nova ordem nao pode repetir paginas.")

        selected_ids = (
            set(self.selected_source_pages)
            if selected_source_pages is None
            else set(selected_source_pages)
        )
        if not selected_ids.issubset(set(normalized)):
            raise ValueError("A selecao contem uma pagina que nao pertence ao documento.")
        if normalized == self.page_order:
            self.selected_pages = {
                index for index, source_page in enumerate(normalized) if source_page in selected_ids
            }
            return False

        before = self._capture_state()
        self.page_order = normalized
        self.selected_pages = {
            index for index, source_page in enumerate(normalized) if source_page in selected_ids
        }
        self._record_change(before)
        return True

    def add_text_box(
        self,
        *,
        logical_page: int,
        text: str,
        x: float,
        y: float,
        width: float,
        height: float,
        font_size: int,
        color: str = "#FFFFFF",
        alignment: str = "left",
    ) -> bool:
        self._require_active()
        normalized_text = str(text).strip()
        if not normalized_text:
            raise ValueError("Informe o texto da caixa.")
        if not 0 <= logical_page < self.page_count:
            raise IndexError("Indice de pagina fora do documento.")
        if width <= 0 or height <= 0:
            raise ValueError("A caixa de texto deve ter largura e altura validas.")
        if font_size < 6 or font_size > 96:
            raise ValueError("O tamanho da fonte deve ficar entre 6 e 96.")
        if alignment not in {"left", "center", "right"}:
            raise ValueError("O alinhamento da caixa de texto e invalido.")

        before = self._capture_state()
        self.text_boxes.append(
            TextBoxElement(
                element_id=uuid4().hex,
                source_page=self.page_order[logical_page],
                text=normalized_text,
                x=max(0.0, min(float(x), 0.98)),
                y=max(0.0, min(float(y), 0.98)),
                width=max(0.01, min(float(width), 1.0)),
                height=max(0.01, min(float(height), 1.0)),
                font_size=int(font_size),
                color=color,
                alignment=alignment,
            )
        )
        self.visual_order.append(self.text_boxes[-1].element_id)
        self.selected_pages = {logical_page}
        self._record_change(before)
        return True

    def update_text_box(
        self,
        element_id: str,
        *,
        text: str | None = None,
        x: float | None = None,
        y: float | None = None,
        width: float | None = None,
        height: float | None = None,
        font_size: int | None = None,
        color: str | None = None,
        alignment: str | None = None,
    ) -> bool:
        self._require_active()
        for index, element in enumerate(self.text_boxes):
            if element.element_id != element_id:
                continue
            normalized_text = element.text if text is None else str(text).strip()
            if not normalized_text:
                raise ValueError("Informe o texto da caixa.")
            normalized_font_size = element.font_size if font_size is None else int(font_size)
            if normalized_font_size < 6 or normalized_font_size > 96:
                raise ValueError("O tamanho da fonte deve ficar entre 6 e 96.")
            normalized_alignment = element.alignment if alignment is None else str(alignment)
            if normalized_alignment not in {"left", "center", "right"}:
                raise ValueError("O alinhamento da caixa de texto e invalido.")
            updated = replace(
                element,
                text=normalized_text,
                x=element.x if x is None else max(0.0, min(float(x), 0.98)),
                y=element.y if y is None else max(0.0, min(float(y), 0.98)),
                width=element.width if width is None else max(0.01, min(float(width), 1.0)),
                height=element.height if height is None else max(0.01, min(float(height), 1.0)),
                font_size=normalized_font_size,
                color=element.color if color is None else str(color),
                alignment=normalized_alignment,
            )
            if updated == element:
                return False
            before = self._capture_state()
            self.text_boxes[index] = updated
            self._record_change(before)
            return True
        raise ValueError("A caixa de texto selecionada nao existe mais.")

    def add_image_element(
        self,
        *,
        logical_page: int,
        path: Path,
        x: float,
        y: float,
        width: float,
        height: float,
        kind: str = "image",
        aspect_ratio: float = 1.0,
    ) -> bool:
        self._require_active()
        if kind not in {"image", "signature"}:
            raise ValueError("Tipo de imagem visual invalido.")
        if not 0 <= logical_page < self.page_count:
            raise IndexError("Indice de pagina fora do documento.")
        source = Path(path)
        if source.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Use uma imagem PNG ou JPEG.")
        normalized_aspect_ratio = float(aspect_ratio)
        if not math.isfinite(normalized_aspect_ratio) or normalized_aspect_ratio <= 0:
            raise ValueError("A proporcao da imagem deve ser maior que zero.")
        before = self._capture_state()
        self.images.append(
            ImageElement(
                element_id=uuid4().hex,
                source_page=self.page_order[logical_page],
                path=source,
                x=max(0.0, min(float(x), 0.98)),
                y=max(0.0, min(float(y), 0.98)),
                width=max(0.01, min(float(width), 1.0)),
                height=max(0.01, min(float(height), 1.0)),
                kind=kind,
                aspect_ratio=normalized_aspect_ratio,
            )
        )
        self.visual_order.append(self.images[-1].element_id)
        self.selected_pages = {logical_page}
        self._record_change(before)
        return True

    def add_shape_element(
        self,
        *,
        logical_page: int,
        kind: str,
        x: float,
        y: float,
        width: float,
        height: float,
        color: str = "#2F80ED",
        stroke_width: float = 2.0,
        filled: bool = False,
    ) -> bool:
        self._require_active()
        if kind not in ShapeElementKind:
            raise ValueError("Tipo de marcacao invalido.")
        if not 0 <= logical_page < self.page_count:
            raise IndexError("Indice de pagina fora do documento.")
        normalized_color = _normalize_annotation_color(color)
        normalized_stroke_width = _normalize_annotation_stroke_width(stroke_width)
        before = self._capture_state()
        self.shapes.append(
            ShapeElement(
                element_id=uuid4().hex,
                source_page=self.page_order[logical_page],
                kind=kind,
                x=max(0.0, min(float(x), 0.98)),
                y=max(0.0, min(float(y), 0.98)),
                width=max(0.01, min(float(width), 1.0)),
                height=max(0.01, min(float(height), 1.0)),
                color=normalized_color,
                stroke_width=normalized_stroke_width,
                filled=bool(filled),
            )
        )
        self.visual_order.append(self.shapes[-1].element_id)
        self.selected_pages = {logical_page}
        self._record_change(before)
        return True

    def add_freehand_element(
        self,
        *,
        logical_page: int,
        points: tuple[tuple[float, float], ...],
        color: str = "#2F80ED",
        stroke_width: float = 2.0,
    ) -> bool:
        self._require_active()
        if not 0 <= logical_page < self.page_count:
            raise IndexError("Indice de pagina fora do documento.")
        if len(points) < 2:
            return False
        normalized_points_list: list[tuple[float, float]] = []
        for x, y in points:
            normalized_x = float(x)
            normalized_y = float(y)
            if not math.isfinite(normalized_x) or not math.isfinite(normalized_y):
                raise ValueError("Os pontos do desenho devem usar numeros validos.")
            normalized_points_list.append(
                (
                    max(0.0, min(normalized_x, 0.98)),
                    max(0.0, min(normalized_y, 0.98)),
                )
            )
        normalized_points = tuple(normalized_points_list)
        normalized_color = _normalize_annotation_color(color)
        normalized_stroke_width = _normalize_annotation_stroke_width(stroke_width)
        before = self._capture_state()
        self.freehand.append(
            FreehandElement(
                element_id=uuid4().hex,
                source_page=self.page_order[logical_page],
                points=normalized_points,
                color=normalized_color,
                stroke_width=normalized_stroke_width,
            )
        )
        self.visual_order.append(self.freehand[-1].element_id)
        self.selected_pages = {logical_page}
        self._record_change(before)
        return True

    def update_visual_element(
        self,
        element_id: str,
        *,
        x: float | None = None,
        y: float | None = None,
        width: float | None = None,
        height: float | None = None,
    ) -> bool:
        self._require_active()
        for collection_name in ("text_boxes", "images", "shapes"):
            collection = getattr(self, collection_name)
            for index, element in enumerate(collection):
                if element.element_id != element_id:
                    continue
                updated = replace(
                    element,
                    x=element.x if x is None else max(0.0, min(float(x), 0.98)),
                    y=element.y if y is None else max(0.0, min(float(y), 0.98)),
                    width=element.width if width is None else max(0.01, min(float(width), 1.0)),
                    height=element.height if height is None else max(0.01, min(float(height), 1.0)),
                )
                if updated == element:
                    return False
                before = self._capture_state()
                collection[index] = updated
                self._record_change(before)
                return True
        raise ValueError("O elemento visual selecionado nao existe mais.")

    def update_annotation_element(
        self,
        element_id: str,
        *,
        color: str | None = None,
        stroke_width: float | None = None,
        filled: bool | None = None,
    ) -> bool:
        self._require_active()
        for index, element in enumerate(self.shapes):
            if element.element_id != element_id:
                continue
            updated = replace(
                element,
                color=(element.color if color is None else _normalize_annotation_color(color)),
                stroke_width=(
                    element.stroke_width
                    if stroke_width is None
                    else _normalize_annotation_stroke_width(stroke_width)
                ),
                filled=element.filled if filled is None else bool(filled),
            )
            if updated == element:
                return False
            before = self._capture_state()
            self.shapes[index] = updated
            self._record_change(before)
            return True
        for index, element in enumerate(self.freehand):
            if element.element_id != element_id:
                continue
            updated = replace(
                element,
                color=(element.color if color is None else _normalize_annotation_color(color)),
                stroke_width=(
                    element.stroke_width
                    if stroke_width is None
                    else _normalize_annotation_stroke_width(stroke_width)
                ),
            )
            if updated == element:
                return False
            before = self._capture_state()
            self.freehand[index] = updated
            self._record_change(before)
            return True
        raise ValueError("A marcacao selecionada nao existe mais.")

    def visual_element(self, element_id: str) -> VisualElement | None:
        for collection in (self.text_boxes, self.images, self.shapes, self.freehand):
            for element in collection:
                if element.element_id == element_id:
                    return element
        return None

    def copy_visual_element(self, element_id: str) -> bool:
        self._require_active()
        element = self.visual_element(element_id)
        if element is None:
            return False
        self.visual_clipboard = element
        return True

    def paste_visual_element(self, *, logical_page: int) -> bool:
        self._require_active()
        if self.visual_clipboard is None:
            return False
        if not 0 <= logical_page < self.page_count:
            raise IndexError("Indice de pagina fora do documento.")
        before = self._capture_state()
        clone = self._clone_visual_element(
            self.visual_clipboard,
            source_page=self.page_order[logical_page],
        )
        self._append_visual_element(clone)
        self.selected_pages = {logical_page}
        self._record_change(before)
        return True

    def duplicate_visual_element(self, element_id: str) -> bool:
        self._require_active()
        element = self.visual_element(element_id)
        if element is None:
            return False
        before = self._capture_state()
        clone = self._clone_visual_element(element, source_page=element.source_page)
        self._append_visual_element(clone)
        self._record_change(before)
        return True

    def move_visual_layer(self, element_id: str, direction: str) -> bool:
        self._require_active()
        if direction not in {"forward", "backward", "front", "back"}:
            raise ValueError("Direcao de camada invalida.")
        element = self.visual_element(element_id)
        if element is None:
            return False
        page_ids = [
            current_id
            for current_id in self.visual_order
            if (current := self.visual_element(current_id)) is not None
            and current.source_page == element.source_page
        ]
        if element_id not in page_ids or len(page_ids) < 2:
            return False
        current_index = page_ids.index(element_id)
        target_index = {
            "forward": min(len(page_ids) - 1, current_index + 1),
            "backward": max(0, current_index - 1),
            "front": len(page_ids) - 1,
            "back": 0,
        }[direction]
        if target_index == current_index:
            return False
        target_id = page_ids[target_index]
        before = self._capture_state()
        source_position = self.visual_order.index(element_id)
        target_position = self.visual_order.index(target_id)
        self.visual_order[source_position], self.visual_order[target_position] = (
            self.visual_order[target_position],
            self.visual_order[source_position],
        )
        self._record_change(before)
        return True

    @staticmethod
    def _clone_visual_element(element: VisualElement, *, source_page: int) -> VisualElement:
        offset = 0.03
        if isinstance(element, FreehandElement):
            max_x = max(point[0] for point in element.points)
            max_y = max(point[1] for point in element.points)
            delta_x = offset if max_x + offset <= 0.98 else -offset
            delta_y = offset if max_y + offset <= 0.98 else -offset
            points = tuple(
                (
                    max(0.0, min(x + delta_x, 0.98)),
                    max(0.0, min(y + delta_y, 0.98)),
                )
                for x, y in element.points
            )
            return replace(
                element,
                element_id=uuid4().hex,
                source_page=source_page,
                points=points,
            )
        delta_x = offset if element.x + element.width + offset <= 1.0 else -offset
        delta_y = offset if element.y + element.height + offset <= 1.0 else -offset
        return replace(
            element,
            element_id=uuid4().hex,
            source_page=source_page,
            x=max(0.0, min(element.x + delta_x, 0.98)),
            y=max(0.0, min(element.y + delta_y, 0.98)),
        )

    def _append_visual_element(self, element: VisualElement) -> None:
        if isinstance(element, TextBoxElement):
            self.text_boxes.append(element)
        elif isinstance(element, ImageElement):
            self.images.append(element)
        elif isinstance(element, ShapeElement):
            self.shapes.append(element)
        else:
            self.freehand.append(element)
        self.visual_order.append(element.element_id)

    def remove_visual_element(self, element_id: str) -> bool:
        self._require_active()
        for collection_name in ("text_boxes", "images", "shapes", "freehand"):
            collection = getattr(self, collection_name)
            for index, element in enumerate(collection):
                if element.element_id != element_id:
                    continue
                before = self._capture_state()
                del collection[index]
                self.visual_order = [
                    current for current in self.visual_order if current != element_id
                ]
                self._record_change(before)
                return True
        return False

    def rotate_selected(self, degrees: int) -> bool:
        self._require_active()
        if degrees % 90 != 0:
            raise ValueError("A rotacao deve usar intervalos de 90 graus.")
        normalized_degrees = degrees % 360
        if normalized_degrees == 0 or not self.selected_pages:
            return False

        before = self._capture_state()
        for source_page in self.selected_source_pages:
            rotation = (self.rotations.get(source_page, 0) + normalized_degrees) % 360
            if rotation:
                self.rotations[source_page] = rotation
            else:
                self.rotations.pop(source_page, None)
        self._record_change(before)
        return True

    def delete_selected(self) -> bool:
        self._require_active()
        if not self.selected_pages:
            return False
        if len(self.selected_pages) >= self.page_count:
            raise ValueError("O documento deve manter pelo menos uma pagina.")

        before = self._capture_state()
        deleted_positions = set(self.selected_pages)
        first_deleted = min(deleted_positions)
        self.page_order = [
            source_page
            for index, source_page in enumerate(self.page_order)
            if index not in deleted_positions
        ]
        remaining_sources = set(self.page_order)
        self.rotations = {
            source_page: rotation
            for source_page, rotation in self.rotations.items()
            if source_page in remaining_sources
        }
        self.selected_pages = {min(first_deleted, self.page_count - 1)}
        self._record_change(before)
        return True

    def restore_deleted_pages(self) -> bool:
        """Restore every missing source page at the end of the current order."""

        self._require_active()
        current_sources = set(self.page_order)
        missing_sources = [
            source_page
            for source_page in range(self.source_page_count)
            if source_page not in current_sources
        ]
        if not missing_sources:
            return False

        before = self._capture_state()
        first_restored = len(self.page_order)
        self.page_order.extend(missing_sources)
        self.selected_pages = set(range(first_restored, len(self.page_order)))
        self._record_change(before)
        return True

    def undo(self) -> bool:
        self._require_active()
        if not self.undo_stack:
            return False
        current = self._capture_state()
        previous = self.undo_stack.pop()
        self.redo_stack.append(current)
        self._restore_state(previous)
        self._refresh_dirty()
        return True

    def redo(self) -> bool:
        self._require_active()
        if not self.redo_stack:
            return False
        current = self._capture_state()
        following = self.redo_stack.pop()
        self.undo_stack.append(current)
        self._restore_state(following)
        self._refresh_dirty()
        return True

    def create_checkpoint(self) -> SessionCheckpoint:
        self._require_active()
        return SessionCheckpoint(
            current=self._capture_state(),
            undo_stack=tuple(self.undo_stack),
            redo_stack=tuple(self.redo_stack),
            saved_state=self._saved_state,
            is_dirty=self.is_dirty,
        )

    def restore_checkpoint(self, checkpoint: SessionCheckpoint) -> None:
        self._require_active()
        self._restore_state(checkpoint.current)
        self.undo_stack = list(checkpoint.undo_stack)
        self.redo_stack = list(checkpoint.redo_stack)
        self._saved_state = checkpoint.saved_state
        self.is_dirty = checkpoint.is_dirty

    def mark_dirty(self) -> None:
        self._require_active()
        self.is_dirty = True

    def mark_saved(self, destination: Path) -> None:
        self._require_active()
        self.save_destination = Path(destination)
        self._saved_state = self._capture_state()
        self.is_dirty = False

    def _capture_state(self) -> DocumentState:
        return DocumentState(
            page_order=tuple(self.page_order),
            rotations=tuple(sorted(self.rotations.items())),
            selected_pages=tuple(sorted(self.selected_pages)),
            text_boxes=tuple(self.text_boxes),
            images=tuple(self.images),
            shapes=tuple(self.shapes),
            freehand=tuple(self.freehand),
            visual_order=tuple(self.visual_order),
        )

    def _restore_state(self, state: DocumentState) -> None:
        self.page_order = list(state.page_order)
        self.rotations = state.rotation_map
        self.selected_pages = set(state.selected_pages)
        self.text_boxes = list(state.text_boxes)
        self.images = list(state.images)
        self.shapes = list(state.shapes)
        self.freehand = list(state.freehand)
        self.visual_order = list(state.visual_order)

    def _record_change(self, before: DocumentState) -> None:
        self.undo_stack.append(before)
        if len(self.undo_stack) > SESSION_HISTORY_LIMIT:
            del self.undo_stack[0]
        self.redo_stack.clear()
        self._refresh_dirty()

    def _refresh_dirty(self) -> None:
        current = self._capture_state()
        self.is_dirty = self._saved_state is None or not current.has_same_content(self._saved_state)

    def _require_active(self) -> None:
        if not self.is_active:
            raise RuntimeError("Nao ha documento ativo.")
