from unittest.mock import Mock, call

from socialflow.modules.posts.controllers.available_tags_coordinator import (
    AvailableTagsCoordinator,
)


def test_prepare_shutdown_marks_coordinator_as_shutting_down():
    """Preparing shutdown must prevent new tag loading."""
    coordinator = Mock()
    coordinator._tag_loading_shutting_down = False
    coordinator._pending_tag_accounts = []

    AvailableTagsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._tag_loading_shutting_down is True


def test_prepare_shutdown_discards_pending_accounts():
    """Queued tag requests must be discarded during shutdown."""
    coordinator = Mock()
    coordinator._pending_tag_accounts = [Mock(), Mock()]

    AvailableTagsCoordinator.prepare_shutdown(coordinator)

    assert coordinator._pending_tag_accounts == []


def test_shutdown_stops_loading_controller():
    """The coordinator must stop its background controller."""
    coordinator = Mock()

    AvailableTagsCoordinator.shutdown(coordinator)

    coordinator._tag_loading_controller.shutdown.assert_called_once_with()


def test_shutdown_prepares_state_before_stopping_controller():
    """Shutdown must prevent queued work before stopping the worker."""
    coordinator = Mock()

    AvailableTagsCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == [
        call.prepare_shutdown(),
        call._tag_loading_controller.shutdown(),
    ]
