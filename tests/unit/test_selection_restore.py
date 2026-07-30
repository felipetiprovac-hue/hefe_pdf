from __future__ import annotations

from pathlib import Path

from hefe_pdf.models.document_session import DocumentSession


def test_restore_deleted_pages_is_undoable_and_preserves_current_order(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "origem.pdf", 4)
    session.reorder_pages([3, 0, 1, 2])
    session.select_pages({2})
    assert session.delete_selected()
    assert session.page_order == [3, 0, 2]

    assert session.restore_deleted_pages()

    assert session.page_order == [3, 0, 2, 1]
    assert session.selected_pages == {3}
    assert session.is_dirty

    assert session.undo()
    assert session.page_order == [3, 0, 2]
    assert session.redo()
    assert session.page_order == [3, 0, 2, 1]


def test_restore_deleted_pages_is_noop_when_document_is_complete(tmp_path: Path) -> None:
    session = DocumentSession()
    session.open_document(tmp_path / "origem.pdf", 2)

    assert not session.restore_deleted_pages()
    assert not session.is_dirty
