from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

VisualElementKind = (
    "text_box",
    "image",
    "signature",
    "rectangle",
    "ellipse",
    "triangle",
    "diamond",
    "line",
    "arrow",
    "highlight",
    "freehand",
)

ShapeElementKind = frozenset(
    {
        "rectangle",
        "ellipse",
        "triangle",
        "diamond",
        "line",
        "arrow",
        "highlight",
    }
)


@dataclass(frozen=True, slots=True)
class TextBoxElement:
    """Text overlay positioned with normalized page coordinates."""

    element_id: str
    source_page: int
    text: str
    x: float
    y: float
    width: float
    height: float
    font_size: int = 14
    color: str = "#1B2430"
    alignment: str = "left"


@dataclass(frozen=True, slots=True)
class ImageElement:
    """Image overlay positioned with normalized page coordinates."""

    element_id: str
    source_page: int
    path: Path
    x: float
    y: float
    width: float
    height: float
    kind: str = "image"
    aspect_ratio: float = 1.0


@dataclass(frozen=True, slots=True)
class ShapeElement:
    """Simple vector annotation positioned with normalized page coordinates."""

    element_id: str
    source_page: int
    kind: str
    x: float
    y: float
    width: float
    height: float
    color: str = "#2F80ED"
    stroke_width: float = 2.0
    filled: bool = False


@dataclass(frozen=True, slots=True)
class FreehandElement:
    """Freehand annotation represented by normalized page points."""

    element_id: str
    source_page: int
    points: tuple[tuple[float, float], ...]
    color: str = "#2F80ED"
    stroke_width: float = 2.0
    kind: str = "freehand"


VisualElement = TextBoxElement | ImageElement | ShapeElement | FreehandElement
