"""Tests for trashed remote post retrieval coordination."""

from unittest.mock import Mock, call

import pytest

from socialflow.modules.posts.controllers.trashed_posts_coordinator import (
    TrashedPostsCoordinator,
)


@pytest.mark.parametrize(
    ("property_name", "state_name", "value"),
    [
        ("loaded_posts", "_loaded_trashed_posts", (object(),)),
        ("loaded_account", "_loaded_trashed_posts_account", object()),
        ("generation", "_trashed_posts_generation", 7),
    ],
)
def test_public_state_properties_return_owned_state(
    property_name,
    state_name,
    value,
):
    """Expose retrieval state without transferring ownership."""
    coordinator = Mock()
    setattr(coordinator, state_name, value)

    descriptor = getattr(TrashedPostsCoordinator, property_name)

    assert descriptor.fget(coordinator) is value
    assert descriptor.fset is None


def test_prepare_shutdown_blocks_further_retrieval():
    """Shutdown preparation invalidates queued retrieval."""
    coordinator = Mock()
    coordinator._remote_trashed_post_loading_shutting_down = False
    coordinator._pending_trashed_post_account = object()

    TrashedPostsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_trashed_post_loading_shutting_down is True
    assert coordinator._pending_trashed_post_account is None


def test_shutdown_prepares_before_stopping_controller():
    """Block queued requests before stopping background execution."""
    coordinator = Mock()

    TrashedPostsCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == [
        call.prepare_shutdown(),
        call._remote_trashed_post_loading_controller.shutdown(),
    ]


def test_shutdown_without_loading_controller():
    """Shutdown remains valid when retrieval is unavailable."""
    coordinator = Mock()
    coordinator._remote_trashed_post_loading_controller = None

    TrashedPostsCoordinator.shutdown(coordinator)

    coordinator.prepare_shutdown.assert_called_once_with()


def test_shutdown_prevents_queued_loading():
    """Queued retrieval must not restart during shutdown."""
    coordinator = Mock()
    controller = Mock()
    controller.is_running = False
    account = object()

    coordinator._remote_trashed_post_loading_controller = controller
    coordinator._remote_trashed_post_loading_shutting_down = True
    coordinator._pending_trashed_post_account = account

    TrashedPostsCoordinator._start_trashed_post_loading(coordinator)

    controller.start.assert_not_called()
    assert coordinator._pending_trashed_post_account is account


def test_outdated_generation_is_rejected():
    """Results from an earlier account session must be ignored."""
    coordinator = Mock()
    account = object()

    coordinator._trashed_post_loading_account = account
    coordinator._selected_wordpress_account.return_value = account
    coordinator._remote_trashed_post_loading_shutting_down = False
    coordinator._pending_trashed_post_account = None
    coordinator._trashed_post_loading_generation = 3
    coordinator._trashed_posts_generation = 4

    assert not TrashedPostsCoordinator._is_current_trashed_post_account(
        coordinator
    )


def test_loaded_posts_preserve_active_restore_interlock():
    """Retrieval must not unlock the panel during an active Restore."""
    coordinator = Mock()
    account = object()
    posts = (object(),)

    coordinator._is_current_trashed_post_account.return_value = True
    coordinator._trashed_post_loading_account = account
    coordinator._is_restoring.return_value = True

    TrashedPostsCoordinator._on_trashed_posts_loaded(
        coordinator,
        posts,
    )

    assert coordinator._loaded_trashed_posts is posts
    assert coordinator._loaded_trashed_posts_account is account

    coordinator._remote_trashed_posts_panel.show_posts.assert_called_once_with(
        posts
    )

    coordinator._remote_trashed_posts_panel.set_restoring.assert_called_once_with(
        True
    )
