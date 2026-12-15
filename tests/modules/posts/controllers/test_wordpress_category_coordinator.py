from unittest.mock import Mock, call

from socialflow.modules.posts.controllers.wordpress_category_coordinator import (
    WordPressCategoryCoordinator,
)


def test_prepare_shutdown_marks_both_workflows_as_shutting_down():
    """Shutdown preparation must block retrieval and creation."""
    coordinator = Mock()
    coordinator._category_creation_shutting_down = False
    coordinator._remote_category_loading_shutting_down = False

    WordPressCategoryCoordinator.prepare_shutdown(coordinator)

    assert coordinator._category_creation_shutting_down is True
    assert coordinator._remote_category_loading_shutting_down is True


def test_prepare_shutdown_discards_pending_requests():
    """Pending category work must not survive shutdown."""
    coordinator = Mock()
    coordinator._pending_created_category_id = 42
    coordinator._pending_remote_category_account = Mock()

    WordPressCategoryCoordinator.prepare_shutdown(coordinator)

    assert coordinator._pending_created_category_id is None
    assert coordinator._pending_remote_category_account is None


def test_shutdown_stops_controllers_in_original_order():
    """Prepare state before stopping retrieval and creation."""
    coordinator = Mock()

    WordPressCategoryCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == [
        call.prepare_shutdown(),
        call._remote_category_loading_controller.shutdown(),
        call._wordpress_category_creation_controller.shutdown(),
    ]


def test_shutdown_accepts_missing_optional_controllers():
    """Category services may be unavailable."""
    coordinator = Mock()
    coordinator._remote_category_loading_controller = None
    coordinator._wordpress_category_creation_controller = None

    WordPressCategoryCoordinator.shutdown(coordinator)

    coordinator.prepare_shutdown.assert_called_once_with()


def test_shutdown_prevents_queued_category_loading():
    """A queued request must not restart during shutdown."""
    coordinator = Mock()
    coordinator._remote_category_loading_shutting_down = True
    coordinator._remote_category_loading_controller.is_running = False
    coordinator._pending_remote_category_account = Mock()

    WordPressCategoryCoordinator._start_remote_category_loading(
        coordinator
    )

    coordinator._remote_category_loading_controller.start.assert_not_called()
