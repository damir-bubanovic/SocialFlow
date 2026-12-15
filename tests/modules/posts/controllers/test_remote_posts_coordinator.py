"""Tests for active remote post retrieval coordination."""

from unittest.mock import Mock, call

import pytest

from socialflow.modules.posts.controllers.remote_posts_coordinator import (
    RemotePostsCoordinator,
)


@pytest.mark.parametrize(
    ("property_name", "state_name", "value"),
    [
        ("loaded_posts", "_loaded_remote_posts", (object(),)),
        ("loaded_account", "_loaded_remote_posts_account", object()),
        ("generation", "_remote_posts_generation", 7),
        ("is_shutting_down", "_remote_post_loading_shutting_down", True),
    ],
)
def test_public_state_properties_return_owned_state(
    property_name,
    state_name,
    value,
):
    """Consumers must read state directly from its owner."""
    coordinator = Mock()
    setattr(coordinator, state_name, value)

    descriptor = getattr(RemotePostsCoordinator, property_name)

    assert descriptor.fget(coordinator) is value
    assert descriptor.fset is None


def test_prepare_shutdown_blocks_further_retrieval():
    """Shutdown preparation invalidates queued retrieval."""
    coordinator = Mock()
    coordinator._remote_post_loading_shutting_down = False
    coordinator._pending_remote_post_account = object()

    RemotePostsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_post_loading_shutting_down is True
    assert coordinator._pending_remote_post_account is None


def test_shutdown_prepares_before_stopping_controller():
    """Prevent new retrieval before stopping background execution."""
    coordinator = Mock()

    RemotePostsCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == [
        call.prepare_shutdown(),
        call._remote_post_loading_controller.shutdown(),
    ]


def test_shutdown_without_loading_controller():
    """Retrieval services may be unavailable."""
    coordinator = Mock()
    coordinator._remote_post_loading_controller = None

    RemotePostsCoordinator.shutdown(coordinator)

    coordinator.prepare_shutdown.assert_called_once_with()


def test_shutdown_prevents_queued_loading():
    """A pending request must not restart during shutdown."""
    coordinator = Mock()
    controller = Mock()
    controller.is_running = False

    account = object()

    coordinator._remote_post_loading_controller = controller
    coordinator._remote_post_loading_shutting_down = True
    coordinator._pending_remote_post_account = account

    RemotePostsCoordinator._start_remote_post_loading(coordinator)

    controller.start.assert_not_called()
    assert coordinator._pending_remote_post_account is account
