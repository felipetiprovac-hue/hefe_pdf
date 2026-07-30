from __future__ import annotations

from dataclasses import dataclass

from hefe_pdf.models.visual_element import (
    FreehandElement,
    ImageElement,
    ShapeElement,
    TextBoxElement,
)


@dataclass(frozen=True, slots=True)
class DocumentState:
    """Immutable structural state used by undo, redo and transactional rollback."""

    page_order: tuple[int, ...]
    rotations: tuple[tuple[int, int], ...]
    selected_pages: tuple[int, ...]
    text_boxes: tuple[TextBoxElement, ...] = ()
    images: tuple[ImageElement, ...] = ()
    shapes: tuple[ShapeElement, ...] = ()
    freehand: tuple[FreehandElement, ...] = ()
    visual_order: tuple[str, ...] = ()

    @property
    def rotation_map(self) -> dict[int, int]:
        return dict(self.rotations)

    def has_same_content(self, other: DocumentState) -> bool:
        return (
            self.page_order == other.page_order
            and self.rotations == other.rotations
            and self.text_boxes == other.text_boxes
            and self.images == other.images
            and self.shapes == other.shapes
            and self.freehand == other.freehand
            and self.visual_order == other.visual_order
        )


@dataclass(frozen=True, slots=True)
class SessionCheckpoint:
    """Complete reversible editing state for an asynchronous UI operation."""

    current: DocumentState
    undo_stack: tuple[DocumentState, ...]
    redo_stack: tuple[DocumentState, ...]
    saved_state: DocumentState | None
    is_dirty: bool
