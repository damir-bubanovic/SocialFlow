"""Remote posts panel editing basic tests."""

from socialflow.modules.posts.controllers.remote_post_editing_coordinator import (
    RemotePostEditingCoordinator,
)
from PySide6.QtCore import Qt
from unittest.mock import Mock
from socialflow.modules.posts.components.remote_posts_panel import RemotePostsPanel

from tests.modules.posts.components.remote_posts_panel_editing_helpers import (
    make_post,
)


def test_editor_is_disabled_without_selected_post(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    assert not panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()


def test_selecting_post_loads_its_content(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((make_post(),))
    panel.posts_list.setCurrentRow(0)

    assert panel.content_editor.isEnabled()
    assert panel.content_editor.toPlainText() == "Original content"
    assert not panel.save_button.isEnabled()


def test_editing_content_enables_save_button(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((make_post(),))
    panel.posts_list.setCurrentRow(0)

    panel.content_editor.setPlainText(
        "Ažurirani sadržaj čćžšđ"
    )

    assert panel.save_button.isEnabled()


def test_unchanged_or_empty_content_cannot_be_saved(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((make_post(),))
    panel.posts_list.setCurrentRow(0)

    assert not panel.save_button.isEnabled()

    panel.content_editor.setPlainText("   ")
    assert not panel.save_button.isEnabled()

    panel.content_editor.setPlainText("Original content")
    assert not panel.save_button.isEnabled()


def test_save_emits_post_id_and_updated_content(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)
    panel.show()

    panel.show_posts((make_post(),))
    panel.posts_list.setCurrentRow(0)

    panel.content_editor.setPlainText(
        "Ažurirani sadržaj čćžšđ"
    )

    with qtbot.waitSignal(
        panel.save_requested,
        timeout=1000,
    ) as signal:
        qtbot.mouseClick(
            panel.save_button,
            Qt.MouseButton.LeftButton,
        )

    assert signal.args == [
        "123",
        "Ažurirani sadržaj čćžšđ",
    ]


def test_loading_resets_editor_and_selection(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((make_post(),))
    panel.posts_list.setCurrentRow(0)

    panel.show_loading()

    assert panel.posts_list.count() == 0
    assert not panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()


def test_switching_posts_displays_correct_content(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123", content="First post"),
        make_post(remote_id="456", content="Second post"),
    ))

    panel.posts_list.setCurrentRow(0)
    assert panel.content_editor.toPlainText() == "First post"

    panel.posts_list.setCurrentRow(1)
    assert panel.content_editor.toPlainText() == "Second post"
    assert not panel.save_button.isEnabled()


def test_successful_remote_post_update_refreshes_posts():
    """A completed successful update reloads remote posts."""
    page = Mock()
    account = Mock()

    page._remote_editing._remote_post_updating_shutting_down = False
    page._remote_posts.generation = 1
    page._remote_editing._remote_post_updating_generation = 1
    page._remote_editing._remote_post_updating_account = account
    page._remote_posts.loaded_account = account
    page._remote_editing._remote_post_update_succeeded = True

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator._on_remote_post_update_finished(page._remote_editing)

    assert page._remote_editing._remote_post_updating_generation is None
    assert page._remote_editing._remote_post_updating_account is None
    assert page._remote_editing._remote_post_update_succeeded is False

    page.remote_posts_panel.status_label.setText.assert_called_once_with(
        "WordPress post updated successfully."
    )
    page._remote_posts.refresh.assert_called_once_with()
    page.remote_posts_panel.restore_editing.assert_not_called()


def test_failed_remote_post_update_restores_editing():
    """A failed update keeps the remote post editable."""
    page = Mock()
    account = Mock()

    page._remote_editing._remote_post_updating_shutting_down = False
    page._remote_posts.generation = 1
    page._remote_editing._remote_post_updating_generation = 1
    page._remote_editing._remote_post_updating_account = account
    page._remote_posts.loaded_account = account
    page._remote_editing._remote_post_update_succeeded = False

    editing = page._remote_editing
    editing._remote_posts = page._remote_posts
    editing._remote_posts_panel = page.remote_posts_panel
    editing._selected_accounts = (
        lambda: page.post_editor.selected_accounts()
    )
    editing._is_trashing = (
        lambda: page._remote_lifecycle.is_trashing
    )
    editing._is_restoring = (
        lambda: page._remote_lifecycle.is_restoring
    )
    editing._sync_category_editing = (
        page._wordpress_categories.sync_editing
    )
    editing._notify = page._notify_post_operation

    RemotePostEditingCoordinator._on_remote_post_update_finished(page._remote_editing)

    assert page._remote_editing._remote_post_updating_generation is None
    assert page._remote_editing._remote_post_updating_account is None
    assert page._remote_editing._remote_post_update_succeeded is False

    page._remote_posts.refresh.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_called_once_with()


def test_save_locks_remote_post_selection(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Updated content")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()
    assert panel.posts_list.currentRow() == 0
    assert not panel.content_editor.isEnabled()


def test_failed_save_restores_selection_and_unsaved_content(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    panel.restore_editing()

    assert panel.posts_list.isEnabled()
    assert panel.posts_list.currentRow() == 0
    assert panel.content_editor.isEnabled()
    assert panel.content_editor.toPlainText() == "Unsaved changes"
    assert panel.save_button.isEnabled()


def test_failed_save_allows_selecting_another_post(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456", content="Second post"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    panel.restore_editing()
    panel.posts_list.setCurrentRow(1)

    assert panel.posts_list.currentRow() == 1
    assert panel.content_editor.toPlainText() == "Second post"
    assert not panel.save_button.isEnabled()


def test_status_save_locks_post_selection_and_restores_on_failure(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)

    panel.post_status_selector.setCurrentIndex(
        panel.post_status_selector.findData("draft")
    )

    with qtbot.waitSignal(
        panel.save_with_status_requested,
        timeout=1000,
    ) as signal:
        panel.save_button.click()

    assert signal.args == [
        "123",
        "Original content",
        None,
        None,
        "draft",
    ]
    assert not panel.posts_list.isEnabled()
    assert panel.posts_list.currentRow() == 0

    panel.restore_editing()

    assert panel.posts_list.isEnabled()
    assert panel.post_status_selector.isEnabled()
    assert panel.post_status_selector.currentData() == "draft"
    assert panel.save_button.isEnabled()


def test_featured_image_save_locks_selection_and_restores_on_failure(
    qtbot,
):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)

    panel.featured_media_checkbox.setChecked(True)
    panel.featured_media_input.setValue(789)

    with qtbot.waitSignal(
        panel.save_with_media_requested,
        timeout=1000,
    ) as signal:
        panel.save_button.click()

    assert signal.args == [
        "123",
        "Original content",
        None,
        789,
    ]
    assert not panel.posts_list.isEnabled()
    assert panel.posts_list.currentRow() == 0

    panel.restore_editing()

    assert panel.posts_list.isEnabled()
    assert panel.featured_media_checkbox.isEnabled()
    assert panel.featured_media_input.isEnabled()
    assert panel.featured_media_input.value() == 789
    assert panel.save_button.isEnabled()


def test_successful_refresh_resets_locked_selection(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Updated content")

    with qtbot.waitSignal(
        panel.save_requested,
        timeout=1000,
    ):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()

    panel.show_loading()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.isEnabled()
    assert panel.posts_list.currentRow() == -1
    assert not panel.save_button.isEnabled()

    panel.show_posts((
        make_post(remote_id="123", content="Updated content"),
        make_post(remote_id="456"),
    ))

    assert panel.posts_list.isEnabled()
    assert panel.posts_list.count() == 2
    assert panel.posts_list.currentRow() == -1
    assert not panel.save_button.isEnabled()

    panel.posts_list.setCurrentRow(0)

    assert panel.content_editor.toPlainText() == "Updated content"
    assert not panel.save_button.isEnabled()


def test_account_switch_clears_locked_remote_post_selection(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()

    # The account-switch path clears the previous account's posts.
    panel.show_empty()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.currentRow() == -1
    assert panel.posts_list.isEnabled()
    assert panel.content_editor.toPlainText() == ""
    assert not panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()


def test_new_account_posts_are_selectable_after_locked_save(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123", content="First account post"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved first account changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()

    panel.show_loading()
    panel.show_posts((
        make_post(remote_id="456", content="Second account post"),
    ))

    assert panel.posts_list.isEnabled()
    assert panel.posts_list.count() == 1
    assert panel.posts_list.currentRow() == -1

    panel.posts_list.setCurrentRow(0)

    assert panel.content_editor.toPlainText() == "Second account post"
    assert panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()


def test_loading_error_clears_locked_remote_post_editor(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()

    panel.show_error("WordPress request failed")

    assert panel.posts_list.count() == 0
    assert panel.posts_list.currentRow() == -1
    assert panel.posts_list.isEnabled()
    assert panel.content_editor.toPlainText() == ""
    assert not panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()
    assert "WordPress request failed" in panel.status_label.text()


def test_remote_post_editor_recovers_after_loading_error(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_error("Temporary WordPress failure")

    panel.show_loading()
    panel.show_posts((
        make_post(remote_id="456", content="Recovered post"),
    ))

    assert panel.posts_list.isEnabled()
    assert panel.posts_list.count() == 1

    panel.posts_list.setCurrentRow(0)

    assert panel.content_editor.isEnabled()
    assert panel.content_editor.toPlainText() == "Recovered post"
    assert not panel.save_button.isEnabled()

    panel.content_editor.setPlainText("Edited recovered post")

    assert panel.save_button.isEnabled()


def test_clearing_account_discards_unsaved_status_change(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
    ))
    panel.posts_list.setCurrentRow(0)

    draft_index = panel.post_status_selector.findData("draft")
    assert draft_index >= 0

    panel.post_status_selector.setCurrentIndex(draft_index)
    assert panel.save_button.isEnabled()

    panel.show_empty()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.isEnabled()
    assert not panel.post_status_selector.isEnabled()
    assert not panel.save_button.isEnabled()

    panel.show_posts((
        make_post(remote_id="456"),
    ))
    panel.posts_list.setCurrentRow(0)

    assert panel.post_status_selector.currentData() == "publish"
    assert not panel.save_button.isEnabled()


def test_late_save_failure_does_not_restore_cleared_account(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Unsaved changes")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    assert not panel.posts_list.isEnabled()

    panel.show_empty()

    # Simulate a delayed failure callback from the previous save.
    panel.restore_editing()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.currentRow() == -1
    assert panel.content_editor.toPlainText() == ""
    assert not panel.content_editor.isEnabled()
    assert not panel.post_status_selector.isEnabled()
    assert not panel.save_button.isEnabled()


def test_late_save_failure_does_not_restore_editor_during_loading(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Updated content")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    panel.show_loading()

    # A delayed save failure must not restore the old post.
    panel.restore_editing()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.currentRow() == -1
    assert panel.content_editor.toPlainText() == ""
    assert not panel.content_editor.isEnabled()
    assert not panel.save_button.isEnabled()
    assert panel.status_label.text() == "Loading WordPress posts..."


def test_late_save_failure_does_not_restore_editor_after_load_error(qtbot):
    panel = RemotePostsPanel()
    qtbot.addWidget(panel)

    panel.show_posts((
        make_post(remote_id="123"),
    ))
    panel.posts_list.setCurrentRow(0)
    panel.content_editor.setPlainText("Updated content")

    with qtbot.waitSignal(panel.save_requested, timeout=1000):
        panel.save_button.click()

    panel.show_error("WordPress connection failed")

    # Simulate a delayed failure callback from the previous save.
    panel.restore_editing()

    assert panel.posts_list.count() == 0
    assert panel.posts_list.currentRow() == -1
    assert panel.content_editor.toPlainText() == ""
    assert not panel.content_editor.isEnabled()
    assert not panel.post_status_selector.isEnabled()
    assert not panel.save_button.isEnabled()
    assert "WordPress connection failed" in panel.status_label.text()
