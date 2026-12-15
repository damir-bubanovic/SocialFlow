from unittest.mock import Mock, call

from socialflow.modules.posts.controllers.remote_tags_coordinator import (
    RemoteTagsCoordinator,
)


def test_prepare_shutdown_blocks_loading():
    """Shutdown preparation prevents further retrieval."""
    coordinator = Mock()
    coordinator._remote_tag_loading_shutting_down = False

    RemoteTagsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_tag_loading_shutting_down is True


def test_prepare_shutdown_clears_pending_request_and_cache():
    """Pending requests and cached tags must not survive shutdown."""
    coordinator = Mock()
    coordinator._pending_remote_tag_account = Mock()
    coordinator._loaded_remote_tags = (Mock(),)
    coordinator._loaded_remote_tags_account = Mock()

    RemoteTagsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._pending_remote_tag_account is None
    assert coordinator._loaded_remote_tags == ()
    assert coordinator._loaded_remote_tags_account is None


def test_shutdown_prepares_state_before_stopping_controller():
    """Prevent queued work before stopping the background controller."""
    coordinator = Mock()

    RemoteTagsCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == [
        call.prepare_shutdown(),
        call._remote_tag_loading_controller.shutdown(),
    ]


def test_shutdown_accepts_missing_optional_controller():
    """Remote tag retrieval may be unavailable."""
    coordinator = Mock()
    coordinator._remote_tag_loading_controller = None

    RemoteTagsCoordinator.shutdown(coordinator)

    coordinator.prepare_shutdown.assert_called_once_with()


def test_shutdown_prevents_queued_request_from_starting():
    """A pending request cannot restart during shutdown."""
    coordinator = Mock()
    coordinator._remote_tag_loading_shutting_down = True
    coordinator._remote_tag_loading_controller.is_running = False
    coordinator._pending_remote_tag_account = Mock()

    RemoteTagsCoordinator._start_remote_tag_loading(coordinator)

    coordinator._remote_tag_loading_controller.start.assert_not_called()


def test_current_account_rejects_outdated_generation():
    """An old request must not overwrite a newer account session."""
    coordinator = Mock()
    account = Mock()

    coordinator._remote_tag_loading_account = account
    coordinator._selected_wordpress_account.return_value = account
    coordinator._remote_tag_loading_shutting_down = False
    coordinator._pending_remote_tag_account = None
    coordinator._remote_tag_loading_generation = 1
    coordinator._remote_tags_generation = 3

    assert (
        RemoteTagsCoordinator._is_current_remote_tag_account(
            coordinator
        )
        is False
    )
