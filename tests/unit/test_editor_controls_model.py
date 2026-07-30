from __future__ import annotations

from pathlib import Path

from hefe_pdf.models.document_session import DocumentSession


def _session_with_visuals(tmp_path: Path) -> DocumentSession:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=2)
    session.add_shape_element(
        logical_page=0,
        kind="rectangle",
        x=0.1,
        y=0.1,
        width=0.2,
        height=0.1,
    )
    session.add_text_box(
        logical_page=0,
        text="Camada superior",
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.1,
        font_size=14,
    )
    return session


def test_copy_and_paste_visual_to_current_page_is_in_memory(tmp_path: Path) -> None:
    session = _session_with_visuals(tmp_path)
    shape = session.shapes[0]
    history_before_copy = len(session.undo_stack)

    assert session.copy_visual_element(shape.element_id)
    assert len(session.undo_stack) == history_before_copy
    assert session.paste_visual_element(logical_page=1)

    pasted = session.shapes[-1]
    assert pasted.element_id != shape.element_id
    assert pasted.source_page == 1
    assert pasted.x == shape.x + 0.03
    assert session.visual_order[-1] == pasted.element_id
    assert session.undo()
    assert len(session.shapes) == 1


def test_duplicate_offsets_element_and_can_be_undone(tmp_path: Path) -> None:
    session = _session_with_visuals(tmp_path)
    text = session.text_boxes[0]

    assert session.duplicate_visual_element(text.element_id)

    duplicate = session.text_boxes[-1]
    assert duplicate.text == text.text
    assert duplicate.element_id != text.element_id
    assert (duplicate.x, duplicate.y) == (text.x + 0.03, text.y + 0.03)
    assert session.undo()
    assert len(session.text_boxes) == 1
    assert session.redo()
    assert len(session.text_boxes) == 2


def test_layer_order_is_tracked_by_history_and_removal(tmp_path: Path) -> None:
    session = _session_with_visuals(tmp_path)
    shape_id = session.shapes[0].element_id
    text_id = session.text_boxes[0].element_id
    assert session.visual_order == [shape_id, text_id]

    assert session.move_visual_layer(shape_id, "front")
    assert session.visual_order == [text_id, shape_id]
    assert session.undo()
    assert session.visual_order == [shape_id, text_id]
    assert session.redo()
    assert session.visual_order == [text_id, shape_id]
    assert session.remove_visual_element(shape_id)
    assert session.visual_order == [text_id]


def test_clipboard_is_cleared_when_document_closes(tmp_path: Path) -> None:
    session = _session_with_visuals(tmp_path)
    assert session.copy_visual_element(session.shapes[0].element_id)

    session.close_document()

    assert session.visual_clipboard is None
    assert not session.visual_order
