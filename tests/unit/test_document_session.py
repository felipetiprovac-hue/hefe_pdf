from __future__ import annotations

from pathlib import Path

import pytest

from hefe_pdf.models.document_session import DocumentSession


def test_session_opens_selects_saves_and_closes(tmp_path: Path) -> None:
    source = tmp_path / "entrada.pdf"
    destination = tmp_path / "saida.pdf"
    session = DocumentSession()

    session.open_document(source, page_count=3)

    assert session.is_active
    assert session.display_name == "entrada.pdf"
    assert session.page_order == [0, 1, 2]
    assert session.selected_pages == {0}
    assert not session.is_dirty

    session.select_page(2)
    session.mark_dirty()
    session.mark_saved(destination)

    assert session.selected_pages == {2}
    assert session.save_destination == destination
    assert not session.is_dirty

    session.close_document()

    assert not session.is_active
    assert session.page_count == 0
    assert session.selected_pages == set()
    assert session.save_destination is None


def test_session_rejects_empty_document(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        DocumentSession().open_document(tmp_path / "vazio.pdf", page_count=0)


def test_session_rejects_page_outside_document(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=2)

    with pytest.raises(IndexError):
        session.select_page(2)


def test_session_requires_active_document_for_dirty_and_saved(tmp_path: Path) -> None:
    session = DocumentSession()

    with pytest.raises(RuntimeError):
        session.mark_dirty()
    with pytest.raises(RuntimeError):
        session.mark_saved(tmp_path / "saida.pdf")


def test_multiple_selection_maps_logical_positions_to_source_pages(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=4)

    session.select_pages({0, 2, 3})

    assert session.selected_pages == {0, 2, 3}
    assert session.selected_source_pages == [0, 2, 3]


def test_reorder_preserves_selected_page_identity_and_supports_undo_redo(
    tmp_path: Path,
) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=4)
    session.select_pages({1, 3})

    assert session.reorder_pages([3, 0, 2, 1])

    assert session.page_order == [3, 0, 2, 1]
    assert session.selected_pages == {0, 3}
    assert session.is_dirty
    assert session.undo()
    assert session.page_order == [0, 1, 2, 3]
    assert session.selected_pages == {1, 3}
    assert not session.is_dirty
    assert session.redo()
    assert session.page_order == [3, 0, 2, 1]
    assert session.selected_pages == {0, 3}
    assert session.is_dirty


def test_reorder_can_use_selection_identity_reported_by_drag_and_drop(
    tmp_path: Path,
) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=3)

    session.reorder_pages([2, 0, 1], selected_source_pages={2})

    assert session.selected_pages == {0}
    assert session.selected_source_pages == [2]


def test_rotation_accumulates_in_quarter_turns_and_returns_to_identity(
    tmp_path: Path,
) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=3)
    session.select_pages({0, 2})

    session.rotate_selected(90)
    session.rotate_selected(-90)

    assert session.rotations == {}
    assert not session.is_dirty
    assert len(session.undo_stack) == 2


def test_delete_keeps_one_page_selected_and_can_be_undone(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=4)
    session.rotations[1] = 90
    session.select_pages({1, 2})

    session.delete_selected()

    assert session.page_order == [0, 3]
    assert session.rotations == {}
    assert session.selected_pages == {1}
    assert session.undo()
    assert session.page_order == [0, 1, 2, 3]
    assert session.rotations == {1: 90}
    assert session.selected_pages == {1, 2}


def test_delete_refuses_to_remove_every_page(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=2)
    session.select_pages({0, 1})

    with pytest.raises(ValueError):
        session.delete_selected()

    assert session.page_order == [0, 1]
    assert not session.is_dirty


def test_saved_state_updates_dirty_status_across_undo(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=3)
    session.rotate_selected(90)
    session.mark_saved(tmp_path / "saida.pdf")
    session.rotate_selected(90)

    assert session.is_dirty
    assert session.undo()
    assert not session.is_dirty


def test_checkpoint_restores_history_after_failed_async_change(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=3)
    session.rotate_selected(90)
    checkpoint = session.create_checkpoint()

    session.delete_selected()
    session.restore_checkpoint(checkpoint)

    assert session.page_order == [0, 1, 2]
    assert session.rotations == {0: 90}
    assert len(session.undo_stack) == 1
    assert not session.redo_stack


def test_visual_elements_are_tracked_by_history(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "entrada.pdf", page_count=2)
    image = tmp_path / "assinatura.png"
    image.write_bytes(b"fake")

    assert session.add_image_element(
        logical_page=0,
        path=image,
        x=0.2,
        y=0.2,
        width=0.3,
        height=0.1,
        kind="signature",
    )
    element_id = session.images[0].element_id
    assert session.add_shape_element(
        logical_page=0,
        kind="highlight",
        x=0.1,
        y=0.4,
        width=0.4,
        height=0.08,
    )
    assert session.is_dirty
    assert not session.is_identity

    assert session.update_visual_element(element_id, x=0.35, width=0.22)
    assert session.images[0].x == 0.35
    assert session.undo()
    assert session.images[0].x == 0.2
    assert session.redo()
    assert session.images[0].x == 0.35
    assert session.remove_visual_element(element_id)
    assert not session.images
