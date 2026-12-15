"""Independent tests for remote media coordination."""

from unittest.mock import Mock

import pytest

from socialflow.modules.posts.controllers.remote_media_coordinator import (
    RemoteMediaCoordinator,
)


def test_prepare_shutdown_blocks_callbacks_before_rejecting_dialog():
    coordinator = Mock()
    coordinator._remote_media_loading_shutting_down = False

    def reject():
        assert coordinator._remote_media_loading_shutting_down is True

    dialog = coordinator._remote_media_dialog
    dialog.reject.side_effect = reject

    RemoteMediaCoordinator.prepare_shutdown(coordinator)

    dialog.reject.assert_called_once_with()


def test_prepare_shutdown_without_dialog():
    coordinator = Mock()
    coordinator._remote_media_dialog = None
    coordinator._remote_media_loading_shutting_down = False

    RemoteMediaCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_media_loading_shutting_down is True


def test_shutdown_delegates_to_loading_controller():
    coordinator = Mock()

    RemoteMediaCoordinator.shutdown(coordinator)

    coordinator._remote_media_loading_controller.shutdown.assert_called_once_with()


def test_shutdown_without_loading_controller():
    coordinator = Mock()
    coordinator._remote_media_loading_controller = None

    RemoteMediaCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == []


@pytest.mark.parametrize(
    "invalid_state",
    [
        None,
        "shutdown",
        "closed_dialog",
        "missing_account",
        "different_loaded_account",
        "different_selected_account",
        "stale_generation",
    ],
)
def test_current_media_session_validation(invalid_state):
    coordinator = Mock()
    account = object()

    coordinator._remote_media_loading_shutting_down = False
    coordinator._remote_media_dialog = Mock()
    coordinator._remote_media_loading_account = account
    coordinator._remote_media_loading_generation = 3

    coordinator._remote_posts.loaded_account = account
    coordinator._remote_posts.generation = 3
    coordinator._selected_wordpress_account.return_value = account

    if invalid_state == "shutdown":
        coordinator._remote_media_loading_shutting_down = True
    elif invalid_state == "closed_dialog":
        coordinator._remote_media_dialog = None
    elif invalid_state == "missing_account":
        coordinator._remote_media_loading_account = None
    elif invalid_state == "different_loaded_account":
        coordinator._remote_posts.loaded_account = object()
    elif invalid_state == "different_selected_account":
        coordinator._selected_wordpress_account.return_value = object()
    elif invalid_state == "stale_generation":
        coordinator._remote_posts.generation = 4

    result = RemoteMediaCoordinator._is_current_remote_media_account(
        coordinator
    )

    assert result is (invalid_state is None)


@pytest.mark.parametrize("dialog_open", [False, True])
def test_loading_completion_preserves_only_open_session(dialog_open):
    coordinator = Mock()
    account = object()
    dialog = Mock() if dialog_open else None

    coordinator._remote_media_dialog = dialog
    coordinator._remote_media_loading_account = account
    coordinator._remote_media_loading_generation = 3

    RemoteMediaCoordinator._on_remote_media_loading_finished(
        coordinator
    )

    assert coordinator._remote_media_dialog is dialog
    assert coordinator._remote_media_loading_account is (
        account if dialog_open else None
    )
    assert coordinator._remote_media_loading_generation == (
        3 if dialog_open else None
    )


@pytest.mark.parametrize(
    "blocked_by",
    [
        "missing_controller",
        "shutdown",
        "running_controller",
        "open_dialog",
    ],
)
def test_browse_rejects_unavailable_picker_session(blocked_by):
    coordinator = Mock()
    controller = Mock()
    controller.is_running = False

    coordinator._remote_media_loading_controller = controller
    coordinator._remote_media_loading_shutting_down = False
    coordinator._remote_media_dialog = None

    if blocked_by == "missing_controller":
        coordinator._remote_media_loading_controller = None
    elif blocked_by == "shutdown":
        coordinator._remote_media_loading_shutting_down = True
    elif blocked_by == "running_controller":
        controller.is_running = True
    elif blocked_by == "open_dialog":
        coordinator._remote_media_dialog = Mock()

    RemoteMediaCoordinator.browse(coordinator)

    coordinator._selected_wordpress_account.assert_not_called()
    controller.start.assert_not_called()
