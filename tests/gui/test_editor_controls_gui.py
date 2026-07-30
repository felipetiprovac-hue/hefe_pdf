from __future__ import annotations

from pathlib import Path

import pytest

from hefe_pdf.ui.main_window import MainWindow


def test_editor_actions_copy_paste_duplicate_and_layers(
    qtbot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    for kind in ("rectangle", "highlight"):
        window.session.add_shape_element(
            logical_page=0,
            kind=kind,
            x=0.2,
            y=0.2,
            width=0.3,
            height=0.1,
        )
    first_id, second_id = window.session.visual_order
    window._active_text_box_id = first_id
    monkeypatch.setattr(window, "_apply_text_box_edit", lambda mutation, **_kwargs: mutation())
    window._update_action_state()

    assert window.copy_visual_action.isEnabled()
    assert not window.paste_visual_action.isEnabled()
    window.copy_active_visual_element()
    window._update_action_state()
    assert window.paste_visual_action.isEnabled()

    window.paste_visual_element()
    pasted_id = window.session.visual_order[-1]
    assert pasted_id not in {first_id, second_id}
    assert window._active_text_box_id == pasted_id

    window.duplicate_active_visual_element()
    duplicate_id = window.session.visual_order[-1]
    assert duplicate_id != pasted_id
    window.move_active_visual_layer("back")
    assert window.session.visual_order[0] == duplicate_id
    window.session.is_dirty = False


def test_overlay_receives_elements_in_layer_order(
    qtbot,
    tmp_path: Path,
) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow()
    qtbot.addWidget(window)
    window.session.open_document(tmp_path / "ativo.pdf", page_count=1)
    window._set_document_active(True)
    window.session.add_shape_element(
        logical_page=0,
        kind="rectangle",
        x=0.1,
        y=0.1,
        width=0.3,
        height=0.2,
    )
    window.session.add_text_box(
        logical_page=0,
        text="Topo",
        x=0.2,
        y=0.2,
        width=0.2,
        height=0.1,
        font_size=14,
    )
    shape_id = window.session.shapes[0].element_id
    text_id = window.session.text_boxes[0].element_id
    window.session.move_visual_layer(shape_id, "front")

    window._update_text_box_overlay()

    assert [item.element_id for item in window.editor_view.text_box_overlay._elements] == [
        text_id,
        shape_id,
    ]
    window.session.is_dirty = False
