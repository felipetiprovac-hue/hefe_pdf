from __future__ import annotations

from importlib.resources import files

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from hefe_pdf.resources.styles.theme import COLORS


def application_icon() -> QIcon:
    """Create the application icon from the packaged brand mark."""

    mark = _asset_pixmap("haf_pdf_mark.png")
    if not mark.isNull():
        icon = QIcon()
        for size in (16, 24, 32, 48, 64, 128, 256):
            canvas = QPixmap(size, size)
            canvas.fill(Qt.GlobalColor.transparent)
            scaled = mark.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            painter = QPainter(canvas)
            painter.drawPixmap((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
            painter.end()
            icon.addPixmap(canvas)
        return icon

    return _generated_application_icon()


def brand_logo_pixmap(width: int, height: int) -> QPixmap:
    """Load the wide brand logo scaled for the requested bounds."""

    pixmap = _asset_pixmap("haf_pdf_logo_wide.png")
    if pixmap.isNull():
        return application_icon().pixmap(width, height)
    return pixmap.scaled(
        width,
        height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


def _asset_pixmap(name: str) -> QPixmap:
    try:
        path = files("hefe_pdf.resources.assets").joinpath(name)
    except (ModuleNotFoundError, FileNotFoundError):
        return QPixmap()
    return QPixmap(str(path))


def _generated_application_icon() -> QIcon:
    """Fallback page mark used when raster assets are unavailable."""

    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        margin = size * 0.10
        page = QRectF(margin, margin * 0.55, size - margin * 2, size - margin * 1.55)
        radius = max(2.0, size * 0.09)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS["primary"]))
        painter.drawRoundedRect(page, radius, radius)

        fold = size * 0.27
        fold_path = QPainterPath()
        fold_path.moveTo(QPointF(page.right() - fold, page.top()))
        fold_path.lineTo(QPointF(page.right(), page.top() + fold))
        fold_path.lineTo(QPointF(page.right() - fold, page.top() + fold))
        fold_path.closeSubpath()
        painter.setBrush(QColor(COLORS["accent"]))
        painter.drawPath(fold_path)

        if size >= 24:
            font = QFont("Segoe UI", max(7, int(size * 0.26)), QFont.Weight.Bold)
            painter.setFont(font)
            painter.setPen(QColor("#FFFFFF"))
            painter.drawText(page.adjusted(0, fold * 0.18, 0, 0), Qt.AlignmentFlag.AlignCenter, "H")

        painter.end()
        icon.addPixmap(pixmap)
    return icon


def action_icon(name: str, *, color: str | None = None) -> QIcon:
    """Create a small, consistent line icon for application actions."""

    icon = QIcon()
    normal_color = color or COLORS["primary"]
    colors_by_mode = (
        (QIcon.Mode.Normal, normal_color),
        (QIcon.Mode.Active, color or COLORS["accent"]),
        (QIcon.Mode.Selected, color or COLORS["accent"]),
        (QIcon.Mode.Disabled, COLORS["disabled"]),
    )
    for size in (16, 20, 24, 32, 48, 64):
        for mode, color in colors_by_mode:
            icon.addPixmap(
                _action_pixmap(name, size, QColor(color)),
                mode,
                QIcon.State.Off,
            )
    return icon


def _action_pixmap(name: str, size: int, color: QColor) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scale = size / 24.0
    painter.scale(scale, scale)
    pen = QPen(color, 1.7)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    draw_function = _ACTION_DRAWERS.get(name, _draw_pages)
    draw_function(painter)
    painter.end()
    return pixmap


def _draw_open(painter: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(3.5, 7.0)
    path.lineTo(9.0, 7.0)
    path.lineTo(11.0, 9.0)
    path.lineTo(20.5, 9.0)
    path.lineTo(19.0, 19.5)
    path.lineTo(4.5, 19.5)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(4.0, 7.0), QPointF(4.0, 5.0))
    painter.drawLine(QPointF(4.0, 5.0), QPointF(10.0, 5.0))
    painter.drawLine(QPointF(10.0, 5.0), QPointF(12.0, 7.0))


def _draw_save(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.0, 3.0, 16.0, 18.0), 1.8, 1.8)
    painter.drawRect(QRectF(7.0, 3.0, 9.0, 6.0))
    painter.drawRoundedRect(QRectF(7.0, 13.0, 10.0, 8.0), 1.2, 1.2)


def _draw_save_as(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(3.5, 3.0, 13.5, 18.0), 1.8, 1.8)
    painter.drawRect(QRectF(6.0, 3.0, 7.5, 5.5))
    painter.drawLine(QPointF(7.0, 17.5), QPointF(13.5, 17.5))
    painter.drawLine(QPointF(14.0, 18.5), QPointF(20.5, 12.0))
    painter.drawLine(QPointF(18.5, 11.0), QPointF(21.5, 14.0))
    painter.drawLine(QPointF(13.5, 19.0), QPointF(13.0, 21.5))
    painter.drawLine(QPointF(13.0, 21.5), QPointF(15.5, 21.0))


def _draw_close(painter: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(5.0, 3.0)
    path.lineTo(14.5, 3.0)
    path.lineTo(19.0, 7.5)
    path.lineTo(19.0, 21.0)
    path.lineTo(5.0, 21.0)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(14.5, 3.5), QPointF(14.5, 7.5))
    painter.drawLine(QPointF(14.5, 7.5), QPointF(18.5, 7.5))
    painter.drawLine(QPointF(9.0, 11.0), QPointF(15.0, 17.0))
    painter.drawLine(QPointF(15.0, 11.0), QPointF(9.0, 17.0))


def _draw_print(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(6.0, 2.5, 12.0, 7.0), 1.2, 1.2)
    painter.drawRoundedRect(QRectF(3.5, 8.0, 17.0, 9.0), 1.6, 1.6)
    painter.drawRoundedRect(QRectF(6.0, 14.0, 12.0, 7.5), 1.2, 1.2)
    painter.drawEllipse(QPointF(17.0, 11.0), 0.8, 0.8)


def _draw_undo(painter: QPainter) -> None:
    path = QPainterPath(QPointF(5.0, 8.5))
    path.cubicTo(QPointF(9.0, 4.5), QPointF(18.5, 5.5), QPointF(20.0, 14.5))
    painter.drawPath(path)
    painter.drawLine(QPointF(5.0, 8.5), QPointF(9.0, 4.5))
    painter.drawLine(QPointF(5.0, 8.5), QPointF(9.0, 12.0))


def _draw_redo(painter: QPainter) -> None:
    path = QPainterPath(QPointF(19.0, 8.5))
    path.cubicTo(QPointF(15.0, 4.5), QPointF(5.5, 5.5), QPointF(4.0, 14.5))
    painter.drawPath(path)
    painter.drawLine(QPointF(19.0, 8.5), QPointF(15.0, 4.5))
    painter.drawLine(QPointF(19.0, 8.5), QPointF(15.0, 12.0))


def _draw_rotate_left(painter: QPainter) -> None:
    painter.drawArc(QRectF(5.0, 5.0, 14.0, 14.0), 35 * 16, 275 * 16)
    painter.drawLine(QPointF(6.5, 5.0), QPointF(3.5, 7.5))
    painter.drawLine(QPointF(3.5, 7.5), QPointF(7.5, 9.0))


def _draw_rotate_right(painter: QPainter) -> None:
    painter.drawArc(QRectF(5.0, 5.0, 14.0, 14.0), 230 * 16, 275 * 16)
    painter.drawLine(QPointF(17.5, 5.0), QPointF(20.5, 7.5))
    painter.drawLine(QPointF(20.5, 7.5), QPointF(16.5, 9.0))


def _draw_delete(painter: QPainter) -> None:
    painter.drawLine(QPointF(4.0, 6.0), QPointF(20.0, 6.0))
    painter.drawLine(QPointF(9.0, 3.5), QPointF(15.0, 3.5))
    painter.drawRoundedRect(QRectF(6.0, 7.0, 12.0, 14.0), 1.5, 1.5)
    painter.drawLine(QPointF(10.0, 10.0), QPointF(10.0, 18.0))
    painter.drawLine(QPointF(14.0, 10.0), QPointF(14.0, 18.0))


def _draw_extract(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.0, 3.0, 13.0, 18.0), 1.5, 1.5)
    painter.drawLine(QPointF(9.0, 12.0), QPointF(21.0, 12.0))
    painter.drawLine(QPointF(17.5, 8.5), QPointF(21.0, 12.0))
    painter.drawLine(QPointF(17.5, 15.5), QPointF(21.0, 12.0))


def _draw_text_box(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.0, 5.0, 16.0, 14.0), 1.4, 1.4)
    painter.drawLine(QPointF(8.0, 9.0), QPointF(16.0, 9.0))
    painter.drawLine(QPointF(12.0, 9.0), QPointF(12.0, 16.0))
    painter.drawLine(QPointF(9.5, 16.0), QPointF(14.5, 16.0))


def _draw_previous(painter: QPainter) -> None:
    painter.drawLine(QPointF(16.0, 5.0), QPointF(9.0, 12.0))
    painter.drawLine(QPointF(9.0, 12.0), QPointF(16.0, 19.0))
    painter.drawLine(QPointF(6.0, 5.0), QPointF(6.0, 19.0))


def _draw_next(painter: QPainter) -> None:
    painter.drawLine(QPointF(8.0, 5.0), QPointF(15.0, 12.0))
    painter.drawLine(QPointF(15.0, 12.0), QPointF(8.0, 19.0))
    painter.drawLine(QPointF(18.0, 5.0), QPointF(18.0, 19.0))


def _draw_zoom(painter: QPainter, *, add: bool) -> None:
    painter.drawEllipse(QRectF(4.0, 4.0, 12.0, 12.0))
    painter.drawLine(QPointF(14.5, 14.5), QPointF(20.5, 20.5))
    painter.drawLine(QPointF(7.5, 10.0), QPointF(12.5, 10.0))
    if add:
        painter.drawLine(QPointF(10.0, 7.5), QPointF(10.0, 12.5))


def _draw_zoom_in(painter: QPainter) -> None:
    _draw_zoom(painter, add=True)


def _draw_zoom_out(painter: QPainter) -> None:
    _draw_zoom(painter, add=False)


def _draw_fit_width(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(3.5, 5.0, 17.0, 14.0), 1.2, 1.2)
    painter.drawLine(QPointF(7.0, 12.0), QPointF(17.0, 12.0))
    painter.drawLine(QPointF(7.0, 12.0), QPointF(9.5, 9.5))
    painter.drawLine(QPointF(7.0, 12.0), QPointF(9.5, 14.5))
    painter.drawLine(QPointF(17.0, 12.0), QPointF(14.5, 9.5))
    painter.drawLine(QPointF(17.0, 12.0), QPointF(14.5, 14.5))


def _draw_fit_page(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(5.0, 2.5, 14.0, 19.0), 1.5, 1.5)
    painter.drawLine(QPointF(8.0, 7.0), QPointF(8.0, 5.0))
    painter.drawLine(QPointF(8.0, 5.0), QPointF(10.0, 5.0))
    painter.drawLine(QPointF(16.0, 17.0), QPointF(16.0, 19.0))
    painter.drawLine(QPointF(16.0, 19.0), QPointF(14.0, 19.0))


def _draw_continuous(painter: QPainter) -> None:
    for top in (3.0, 9.5, 16.0):
        painter.drawRoundedRect(QRectF(5.0, top, 14.0, 4.5), 0.8, 0.8)


def _draw_pages(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(7.0, 3.0, 12.0, 16.0), 1.4, 1.4)
    painter.drawLine(QPointF(5.0, 6.0), QPointF(5.0, 21.0))
    painter.drawLine(QPointF(5.0, 21.0), QPointF(16.0, 21.0))
    painter.drawLine(QPointF(10.0, 8.0), QPointF(16.0, 8.0))
    painter.drawLine(QPointF(10.0, 12.0), QPointF(16.0, 12.0))


def _draw_merge(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(3.0, 3.0, 8.0, 14.0), 1.2, 1.2)
    painter.drawRoundedRect(QRectF(13.0, 3.0, 8.0, 14.0), 1.2, 1.2)
    painter.drawLine(QPointF(7.0, 20.0), QPointF(17.0, 20.0))
    painter.drawLine(QPointF(7.0, 16.5), QPointF(7.0, 20.0))
    painter.drawLine(QPointF(17.0, 16.5), QPointF(17.0, 20.0))
    painter.drawLine(QPointF(12.0, 20.0), QPointF(12.0, 22.0))


def _draw_split(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(5.0, 2.5, 14.0, 19.0), 1.4, 1.4)
    painter.drawLine(QPointF(12.0, 4.5), QPointF(12.0, 8.0))
    painter.drawLine(QPointF(12.0, 10.0), QPointF(12.0, 13.5))
    painter.drawLine(QPointF(12.0, 15.5), QPointF(12.0, 19.5))
    painter.drawLine(QPointF(10.0, 12.0), QPointF(6.5, 12.0))
    painter.drawLine(QPointF(6.5, 12.0), QPointF(8.5, 10.0))
    painter.drawLine(QPointF(6.5, 12.0), QPointF(8.5, 14.0))
    painter.drawLine(QPointF(14.0, 12.0), QPointF(17.5, 12.0))
    painter.drawLine(QPointF(17.5, 12.0), QPointF(15.5, 10.0))
    painter.drawLine(QPointF(17.5, 12.0), QPointF(15.5, 14.0))


def _draw_images_to_pdf(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(3.5, 4.0, 8.0, 10.0), 1.1, 1.1)
    painter.drawLine(QPointF(4.8, 11.0), QPointF(6.2, 8.5))
    painter.drawLine(QPointF(6.2, 8.5), QPointF(8.0, 10.2))
    painter.drawLine(QPointF(8.0, 10.2), QPointF(10.3, 6.8))
    painter.drawEllipse(QPointF(6.0, 6.9), 0.8, 0.8)
    painter.drawRoundedRect(QRectF(13.0, 3.5, 8.5, 16.0), 1.2, 1.2)
    painter.drawLine(QPointF(15.0, 7.0), QPointF(19.0, 7.0))
    painter.drawLine(QPointF(15.0, 10.0), QPointF(19.0, 10.0))
    painter.drawLine(QPointF(15.0, 13.0), QPointF(19.0, 13.0))
    painter.drawLine(QPointF(11.0, 12.0), QPointF(14.0, 12.0))
    painter.drawLine(QPointF(14.0, 12.0), QPointF(12.0, 10.0))
    painter.drawLine(QPointF(14.0, 12.0), QPointF(12.0, 14.0))


def _draw_pdf_to_images(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.0, 3.5, 8.5, 16.0), 1.2, 1.2)
    painter.drawLine(QPointF(6.0, 7.0), QPointF(10.0, 7.0))
    painter.drawLine(QPointF(6.0, 10.0), QPointF(10.0, 10.0))
    painter.drawLine(QPointF(6.0, 13.0), QPointF(10.0, 13.0))
    painter.drawLine(QPointF(13.0, 12.0), QPointF(16.0, 12.0))
    painter.drawLine(QPointF(16.0, 12.0), QPointF(14.0, 10.0))
    painter.drawLine(QPointF(16.0, 12.0), QPointF(14.0, 14.0))
    painter.drawRoundedRect(QRectF(17.0, 4.0, 3.8, 3.8), 0.6, 0.6)
    painter.drawRoundedRect(QRectF(17.0, 10.0, 3.8, 3.8), 0.6, 0.6)
    painter.drawRoundedRect(QRectF(17.0, 16.0, 3.8, 3.8), 0.6, 0.6)


def _draw_watermark(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(5.0, 3.0, 14.0, 18.0), 1.4, 1.4)
    painter.drawLine(QPointF(8.0, 7.0), QPointF(16.0, 7.0))
    painter.drawLine(QPointF(8.0, 17.0), QPointF(16.0, 17.0))
    painter.save()
    painter.translate(12.0, 12.0)
    painter.rotate(-32)
    font = QFont("Segoe UI", 5, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(QRectF(-7.0, -3.0, 14.0, 6.0), Qt.AlignmentFlag.AlignCenter, "HEFE")
    painter.restore()


def _draw_page_numbers(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(5.0, 3.0, 14.0, 18.0), 1.4, 1.4)
    painter.drawLine(QPointF(8.0, 7.0), QPointF(16.0, 7.0))
    painter.drawLine(QPointF(8.0, 10.0), QPointF(16.0, 10.0))
    font = QFont("Segoe UI", 6, QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(QRectF(8.0, 13.0, 8.0, 6.0), Qt.AlignmentFlag.AlignCenter, "1")


def _draw_compress(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(5.0, 3.0, 14.0, 18.0), 1.4, 1.4)
    painter.drawLine(QPointF(8.0, 7.0), QPointF(16.0, 7.0))
    painter.drawLine(QPointF(8.0, 17.0), QPointF(16.0, 17.0))
    painter.drawLine(QPointF(12.0, 8.5), QPointF(12.0, 14.5))
    painter.drawLine(QPointF(8.8, 11.5), QPointF(12.0, 8.5))
    painter.drawLine(QPointF(15.2, 11.5), QPointF(12.0, 8.5))
    painter.drawLine(QPointF(8.8, 11.5), QPointF(12.0, 14.5))
    painter.drawLine(QPointF(15.2, 11.5), QPointF(12.0, 14.5))


def _draw_more(painter: QPainter) -> None:
    for x in (7.0, 12.0, 17.0):
        painter.drawEllipse(QPointF(x, 12.0), 1.1, 1.1)


def _draw_shapes(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(3.8, 4.0, 7.4, 7.0), 1.0, 1.0)
    painter.drawEllipse(QRectF(13.2, 4.0, 7.0, 7.0))
    path = QPainterPath()
    path.moveTo(7.6, 14.0)
    path.lineTo(11.3, 20.0)
    path.lineTo(3.9, 20.0)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(13.0, 18.0), QPointF(20.5, 13.5))
    painter.drawLine(QPointF(17.8, 13.2), QPointF(20.5, 13.5))
    painter.drawLine(QPointF(19.0, 16.0), QPointF(20.5, 13.5))


def _draw_shape_rectangle(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.5, 6.0, 15.0, 12.0), 1.4, 1.4)


def _draw_shape_ellipse(painter: QPainter) -> None:
    painter.drawEllipse(QRectF(4.5, 6.0, 15.0, 12.0))


def _draw_shape_triangle(painter: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12.0, 4.5)
    path.lineTo(20.0, 19.0)
    path.lineTo(4.0, 19.0)
    path.closeSubpath()
    painter.drawPath(path)


def _draw_shape_diamond(painter: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12.0, 3.5)
    path.lineTo(20.0, 12.0)
    path.lineTo(12.0, 20.5)
    path.lineTo(4.0, 12.0)
    path.closeSubpath()
    painter.drawPath(path)


def _draw_shape_line(painter: QPainter) -> None:
    painter.drawLine(QPointF(4.5, 18.0), QPointF(19.5, 6.0))


def _draw_shape_arrow(painter: QPainter) -> None:
    painter.drawLine(QPointF(4.5, 17.5), QPointF(19.0, 6.0))
    painter.drawLine(QPointF(14.8, 5.6), QPointF(19.0, 6.0))
    painter.drawLine(QPointF(18.6, 10.2), QPointF(19.0, 6.0))


def _draw_shape_highlight(painter: QPainter) -> None:
    painter.drawRoundedRect(QRectF(4.5, 8.0, 15.0, 8.0), 1.2, 1.2)
    painter.drawLine(QPointF(7.0, 12.0), QPointF(17.0, 12.0))


def _draw_shape_fill(painter: QPainter) -> None:
    fill = QColor(painter.pen().color())
    outline = QColor(COLORS["primary"]) if fill.lightness() > 210 else fill.darker(140)
    painter.save()
    painter.setPen(QPen(outline, 1.4))
    painter.setBrush(fill)
    painter.drawRoundedRect(QRectF(5.0, 5.0, 14.0, 14.0), 1.5, 1.5)
    painter.restore()


_ACTION_DRAWERS = {
    "open": _draw_open,
    "save": _draw_save,
    "save-as": _draw_save_as,
    "close": _draw_close,
    "print": _draw_print,
    "undo": _draw_undo,
    "redo": _draw_redo,
    "rotate-left": _draw_rotate_left,
    "rotate-right": _draw_rotate_right,
    "delete": _draw_delete,
    "extract": _draw_extract,
    "text-box": _draw_text_box,
    "previous": _draw_previous,
    "next": _draw_next,
    "zoom-in": _draw_zoom_in,
    "zoom-out": _draw_zoom_out,
    "fit-width": _draw_fit_width,
    "fit-page": _draw_fit_page,
    "continuous": _draw_continuous,
    "pages": _draw_pages,
    "merge": _draw_merge,
    "split": _draw_split,
    "images-to-pdf": _draw_images_to_pdf,
    "pdf-to-images": _draw_pdf_to_images,
    "watermark": _draw_watermark,
    "page-numbers": _draw_page_numbers,
    "compress": _draw_compress,
    "more": _draw_more,
    "shapes": _draw_shapes,
    "shape-rectangle": _draw_shape_rectangle,
    "shape-ellipse": _draw_shape_ellipse,
    "shape-triangle": _draw_shape_triangle,
    "shape-diamond": _draw_shape_diamond,
    "shape-line": _draw_shape_line,
    "shape-arrow": _draw_shape_arrow,
    "shape-highlight": _draw_shape_highlight,
    "shape-fill": _draw_shape_fill,
}
