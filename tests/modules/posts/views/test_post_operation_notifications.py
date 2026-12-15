"""Regression tests for Trash and Restore notifications."""

from socialflow.modules.posts.controllers.trashed_posts_coordinator import TrashedPostsCoordinator
from unittest.mock import Mock

import pytest

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.modules.posts.views.posts_page import PostsPage


def create_page():
    """Create an isolated operation context."""
    page = Mock()
    account = object()

    page._notify_post_operation.side_effect = (
        lambda *args: PostsPage._notify_post_operation(page, *args)
    )

    page._remote_posts.loaded_account = account
    page._trashed_posts.loaded_account = account
    page._selected_wordpress_account.return_value = account

    page._remote_posts.generation = 3
    page._trashed_posts.generation = 5

    page._remote_post_trashing_account = account
    page._remote_post_trashing_generation = 3
    page._remote_post_trashing_succeeded = False
    page._remote_post_trashing_shutting_down = False

    page._remote_post_restoring_account = account
    page._remote_post_restoring_generation = 5
    page._remote_post_restoring_succeeded = False
    page._remote_post_restoring_shutting_down = False

    page._trashed_posts._is_current_trashed_post_account.return_value = True
    page._remote_post_restoring_controller = None

    return page


def assert_notification(page, severity, title, message):
    """Verify the emitted notification and its safe content."""
    page.notification_requested.emit.assert_called_once_with(
        Notification(
            severity=severity,
            title=title,
            message=message,
            source="posts",
        )
    )

    notification = (
        page.notification_requested.emit.call_args.args[0]
    )

    assert notification.technical_details is None
    assert "secret-token" not in notification.message


@pytest.mark.parametrize(
    "operation, title, message",
    [
        (
            "trash",
            "Post moved to Trash",
            "The WordPress post was moved to Trash successfully.",
        ),
        (
            "restore",
            "Post restored",
            "The WordPress post was restored successfully.",
        ),
    ],
)
def test_successful_operation_emits_one_notification(
    operation,
    title,
    message,
):
    page = create_page()

    if operation == "trash":
        PostsPage._on_remote_post_trashed(page)
        PostsPage._on_remote_post_trash_finished(page)
    else:
        PostsPage._on_remote_post_restored(page)
        PostsPage._on_remote_post_restore_finished(page)

    assert_notification(
        page,
        NotificationSeverity.SUCCESS,
        title,
        message,
    )

    page._remote_posts.refresh.assert_called_once_with()
    page._trashed_posts.refresh.assert_called_once_with()


@pytest.mark.parametrize(
    "operation, title, message",
    [
        (
            "trash",
            "Unable to move post to Trash",
            "The WordPress post could not be moved to Trash.",
        ),
        (
            "restore",
            "Post restoration failed",
            "The WordPress post could not be restored.",
        ),
    ],
)
def test_failed_operation_emits_safe_notification(
    operation,
    title,
    message,
):
    page = create_page()

    error = "Sensitive remote error: secret-token"

    if operation == "trash":
        PostsPage._on_remote_post_trash_error(page, error)
        PostsPage._on_remote_post_trash_finished(page)
    else:
        PostsPage._on_remote_post_restore_error(page, error)
        PostsPage._on_remote_post_restore_finished(page)

    assert_notification(
        page,
        NotificationSeverity.ERROR,
        title,
        message,
    )

    page._remote_posts.refresh.assert_not_called()
    page._trashed_posts.refresh.assert_not_called()


@pytest.mark.parametrize(
    "operation",
    ["trash", "restore"],
)
def test_stale_operation_does_not_emit_notification(operation):
    page = create_page()

    if operation == "trash":
        page._remote_posts.generation += 1

        PostsPage._on_remote_post_trash_error(
            page,
            "Stale error: secret-token",
        )

        PostsPage._on_remote_post_trashed(page)
        PostsPage._on_remote_post_trash_finished(page)
    else:
        page._trashed_posts.generation += 1

        PostsPage._on_remote_post_restore_error(
            page,
            "Stale error: secret-token",
        )

        PostsPage._on_remote_post_restored(page)
        PostsPage._on_remote_post_restore_finished(page)

    page.notification_requested.emit.assert_not_called()
    page._remote_posts.refresh.assert_not_called()
    page._trashed_posts.refresh.assert_not_called()


def test_shutdown_suppresses_operation_notifications():
    page = create_page()

    page._remote_post_trashing_shutting_down = True
    page._remote_post_restoring_shutting_down = True

    PostsPage._on_remote_post_trashed(page)
    PostsPage._on_remote_post_trash_error(page, "Late error")
    PostsPage._on_remote_post_trash_finished(page)

    PostsPage._on_remote_post_restored(page)
    PostsPage._on_remote_post_restore_error(page, "Late error")
    PostsPage._on_remote_post_restore_finished(page)

    page.notification_requested.emit.assert_not_called()
    page._remote_posts.refresh.assert_not_called()
    page._trashed_posts.refresh.assert_not_called()


def test_trash_retrieval_error_emits_safe_notification():
    page = create_page()

    page._trashed_posts._remote_trashed_posts_panel = (
        page.remote_trashed_posts_panel
    )
    page._trashed_posts._notify = page._notify_post_operation
    page._trashed_posts._selected_wordpress_account = (
        page._selected_wordpress_account
    )
    page._trashed_posts._is_restoring.side_effect = lambda: (
        page._remote_post_restoring_controller is not None
        and page._remote_post_restoring_controller.is_running
    )

    TrashedPostsCoordinator._on_trashed_posts_error(
        page._trashed_posts,
        "Sensitive retrieval error: secret-token",
    )

    assert_notification(
        page,
        NotificationSeverity.ERROR,
        "Trash retrieval failed",
        "Trashed WordPress posts could not be retrieved.",
    )

    assert page._trashed_posts._loaded_trashed_posts == ()
    assert page._trashed_posts._loaded_trashed_posts_account is None


def test_stale_trash_retrieval_error_is_ignored():
    page = create_page()

    page._trashed_posts._remote_trashed_posts_panel = (
        page.remote_trashed_posts_panel
    )
    page._trashed_posts._notify = page._notify_post_operation
    page._trashed_posts._selected_wordpress_account = (
        page._selected_wordpress_account
    )
    page._trashed_posts._is_restoring.side_effect = lambda: (
        page._remote_post_restoring_controller is not None
        and page._remote_post_restoring_controller.is_running
    )

    page._trashed_posts._is_current_trashed_post_account.return_value = False

    TrashedPostsCoordinator._on_trashed_posts_error(
        page._trashed_posts,
        "Stale retrieval error: secret-token",
    )

    page.notification_requested.emit.assert_not_called()
    page.remote_trashed_posts_panel.show_error.assert_not_called()
