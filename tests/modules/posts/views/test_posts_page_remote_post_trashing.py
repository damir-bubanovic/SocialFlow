
from socialflow.modules.posts.controllers.remote_post_editing_coordinator import (
    RemotePostEditingCoordinator,
)
from socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator import RemotePostLifecycleCoordinator
from unittest.mock import Mock, patch
from unittest.mock import PropertyMock

import pytest
from PySide6.QtWidgets import QMessageBox

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.views.posts_page import PostsPage


def make_trash_page():
    """Build an isolated page with a selected WordPress post."""
    page = Mock()

    account = Mock()
    account.destination = PublishingDestination.WORDPRESS

    post = Mock()
    post.remote_id = "42"
    post.title = "Example WordPress post"

    trash_controller = Mock()
    trash_controller.is_running = False

    update_controller = Mock()
    update_controller.is_running = False

    page._remote_lifecycle._remote_post_trashing_controller = trash_controller
    page._remote_editing._remote_post_updating_controller = update_controller
    page._remote_lifecycle._remote_post_trashing_shutting_down = False
    page._remote_lifecycle._remote_post_trashing_account = None
    page._remote_lifecycle._remote_post_trashing_generation = None
    page._remote_lifecycle._remote_post_trashing_succeeded = False

    page._remote_posts.generation = 3
    page._remote_posts.loaded_account = account
    page._remote_posts.loaded_posts = (post,)

    # noinspection PyProtectedMember
    page._selected_wordpress_account.return_value = account
    page.remote_posts_panel.posts_list.currentRow.return_value = 0

    lifecycle = page._remote_lifecycle
    lifecycle._dialog_parent = page
    lifecycle._remote_posts = page._remote_posts
    lifecycle._trashed_posts = page._trashed_posts
    lifecycle._remote_posts_panel = page.remote_posts_panel
    lifecycle._remote_trashed_posts_panel = (
        page.remote_trashed_posts_panel
    )
    lifecycle._selected_wordpress_account = (
        lambda: page._selected_wordpress_account()
    )
    lifecycle._is_updating.side_effect = (
        lambda: RemotePostEditingCoordinator.is_updating.fget(
            page._remote_editing
        )
    )
    lifecycle._notify = page._notify_post_operation
    if '_remote_post_restoring_controller' not in vars(lifecycle):
        lifecycle._remote_post_restoring_controller = None
    if '_remote_post_trashing_controller' not in vars(lifecycle):
        lifecycle._remote_post_trashing_controller = None
    type(lifecycle).is_trashing = PropertyMock(
        side_effect=lambda: (
            RemotePostLifecycleCoordinator.is_trashing.fget(
                lifecycle
            )
        )
    )
    type(lifecycle).is_restoring = PropertyMock(
        side_effect=lambda: (
            RemotePostLifecycleCoordinator.is_restoring.fget(
                lifecycle
            )
        )
    )

    return page, trash_controller, update_controller, account


@pytest.mark.parametrize(
    "answer",
    [
        QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.Cancel,
    ],
)
def test_trash_confirmation_rejected_does_not_start(answer):
    page, controller, _, _ = make_trash_page()

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
        return_value=answer,
    ):
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, "42")

    controller.start.assert_not_called()
    page.remote_posts_panel.set_trashing.assert_not_called()


def test_trash_confirmation_starts_selected_post():
    page, controller, _, account = make_trash_page()

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
        return_value=QMessageBox.StandardButton.Yes,
    ) as confirmation:
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, "42")

    controller.start.assert_called_once_with(
        account=account,
        post_id=42,
    )
    page.remote_posts_panel.set_trashing.assert_called_once_with(True)

    assert page._remote_lifecycle._remote_post_trashing_account is account
    assert page._remote_lifecycle._remote_post_trashing_generation == 3
    assert page._remote_lifecycle._remote_post_trashing_succeeded is False

    assert "does not permanently delete" in confirmation.call_args.args[2]


@pytest.mark.parametrize(
    "remote_id",
    ["41", "invalid", "0", "-1"],
)
def test_trash_rejects_invalid_or_mismatched_post(remote_id):
    page, controller, _, _ = make_trash_page()

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
    ) as confirmation:
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, remote_id)

    confirmation.assert_not_called()
    controller.start.assert_not_called()


def test_trash_rejects_other_selected_account():
    page, controller, _, _ = make_trash_page()

    page._selected_wordpress_account.return_value = Mock()

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
    ) as confirmation:
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, "42")

    confirmation.assert_not_called()
    controller.start.assert_not_called()


@pytest.mark.parametrize(
    "running_controller",
    ["trash", "update"],
)
def test_trash_cannot_start_during_conflicting_operation(
    running_controller,
):
    page, trash_controller, update_controller, _ = make_trash_page()

    if running_controller == "trash":
        trash_controller.is_running = True
    else:
        update_controller.is_running = True

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
    ) as confirmation:
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, "42")

    confirmation.assert_not_called()
    trash_controller.start.assert_not_called()


def test_trash_revalidates_selection_after_confirmation():
    page, controller, _, _ = make_trash_page()

    def change_selection(*_args, **_kwargs):
        page.remote_posts_panel.posts_list.currentRow.return_value = 1
        return QMessageBox.StandardButton.Yes

    with patch(
        "socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator.QMessageBox.question",
        side_effect=change_selection,
    ):
        RemotePostLifecycleCoordinator.trash(page._remote_lifecycle, "42")

    controller.start.assert_not_called()
    page.remote_posts_panel.set_trashing.assert_not_called()


def test_successful_trash_refreshes_remote_posts():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3

    RemotePostLifecycleCoordinator._on_remote_post_trashed(page._remote_lifecycle)

    assert page._remote_lifecycle._remote_post_trashing_succeeded is True

    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    page._remote_posts.refresh.assert_called_once_with()
    page.remote_posts_panel.restore_editing.assert_not_called()

    assert page._remote_lifecycle._remote_post_trashing_account is None
    assert page._remote_lifecycle._remote_post_trashing_generation is None
    assert page._remote_lifecycle._remote_post_trashing_succeeded is False


def test_failed_trash_restores_editing_without_refresh():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3

    RemotePostLifecycleCoordinator._on_remote_post_trash_error(page._remote_lifecycle, "HTTP 403")
    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    page.remote_posts_panel.status_label.setText.assert_called_once_with(
        "The WordPress post could not be moved to Trash."
    )
    page.remote_posts_panel.restore_editing.assert_called_once_with()
    page._remote_posts.refresh.assert_not_called()


def test_trash_completion_ignores_stale_account():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3
    page._remote_lifecycle._remote_post_trashing_succeeded = True
    page._remote_posts.loaded_account = Mock()

    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    page._remote_posts.refresh.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_not_called()


def test_trash_completion_ignores_stale_generation():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 2
    page._remote_lifecycle._remote_post_trashing_succeeded = True

    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    page._remote_posts.refresh.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_not_called()


def test_trash_callbacks_ignored_during_shutdown():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_shutting_down = True
    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3

    RemotePostLifecycleCoordinator._on_remote_post_trashed(page._remote_lifecycle)
    RemotePostLifecycleCoordinator._on_remote_post_trash_error(page._remote_lifecycle, "HTTP 500")
    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    assert page._remote_lifecycle._remote_post_trashing_succeeded is False
    page._remote_posts.refresh.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_not_called()
    page.remote_posts_panel.status_label.setText.assert_not_called()



def test_save_during_trash_does_not_restore_editing():
    """A rejected Save must not unlock an active Trash operation."""
    page, trash_controller, update_controller, _ = (
        make_trash_page()
    )

    trash_controller.is_running = True

    RemotePostEditingCoordinator.save(
        page._remote_editing,
        "42",
        "Updated WordPress content",
    )

    update_controller.start.assert_not_called()
    page.remote_posts_panel.restore_editing.assert_not_called()
    page.remote_posts_panel.save_button.setEnabled.assert_not_called()
    page.remote_posts_panel.content_editor.setEnabled.assert_not_called()


def test_trash_error_ignored_after_account_switch():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3

    # The user selected a different WordPress account.
    page._remote_posts.loaded_account = Mock()

    RemotePostLifecycleCoordinator._on_remote_post_trash_error(
        page._remote_lifecycle,
        "HTTP 403",
    )

    page.remote_posts_panel.status_label.setText.assert_not_called()


def test_successful_trash_refreshes_both_post_lists():
    page, _, _, account = make_trash_page()

    page._remote_lifecycle._remote_post_trashing_account = account
    page._remote_lifecycle._remote_post_trashing_generation = 3
    page._remote_lifecycle._remote_post_trashing_succeeded = True

    RemotePostLifecycleCoordinator._on_remote_post_trash_finished(page._remote_lifecycle)

    page._remote_posts.refresh.assert_called_once_with()
    page._trashed_posts.refresh.assert_called_once_with()
    page.remote_posts_panel.restore_editing.assert_not_called()


def test_trash_blocked_when_update_starts_during_confirmation():
    """Revalidate update activity after modal confirmation."""
    page, controller, _, _ = make_trash_page()
    lifecycle = page._remote_lifecycle

    update_controller = (
        page._remote_editing._remote_post_updating_controller
    )

    assert update_controller.is_running is False

    def confirm(*args, **kwargs):
        update_controller.is_running = True
        return QMessageBox.StandardButton.Yes

    with patch(
        "socialflow.modules.posts.controllers."
        "remote_post_lifecycle_coordinator.QMessageBox.question",
        side_effect=confirm,
    ) as question:
        RemotePostLifecycleCoordinator.trash(lifecycle, "42")

    question.assert_called_once()
    controller.start.assert_not_called()

    page.remote_posts_panel.set_trashing.assert_not_called()

    assert lifecycle._is_updating.call_count == 2
