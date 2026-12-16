"""Independent tests for remote post editing coordination."""

from unittest.mock import Mock

import pytest

from socialflow.modules.posts.controllers.remote_post_editing_coordinator import (
    RemotePostEditingCoordinator,
)


@pytest.mark.parametrize(
    ("property_name", "attribute_name"),
    [
        ("updating_account", "_remote_post_updating_account"),
    ],
)
def test_read_only_operation_properties(
    property_name,
    attribute_name,
):
    coordinator = Mock()
    value = object()

    setattr(coordinator, attribute_name, value)

    descriptor = getattr(
        RemotePostEditingCoordinator,
        property_name,
    )

    assert descriptor.fget(coordinator) is value
    assert descriptor.fset is None


@pytest.mark.parametrize(
    ("controller_available", "running", "expected"),
    [
        (False, False, False),
        (True, False, False),
        (True, True, True),
    ],
)
def test_is_updating(
    controller_available,
    running,
    expected,
):
    coordinator = Mock()

    coordinator._remote_post_updating_controller = (
        Mock(is_running=running)
        if controller_available
        else None
    )

    assert (
        RemotePostEditingCoordinator.is_updating.fget(coordinator)
        is expected
    )


def test_prepare_shutdown_prevents_further_updates():
    coordinator = Mock()
    coordinator._remote_post_updating_shutting_down = False

    RemotePostEditingCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_post_updating_shutting_down is True


def test_shutdown_stops_update_controller():
    coordinator = Mock()

    RemotePostEditingCoordinator.shutdown(coordinator)

    coordinator._remote_post_updating_controller.shutdown.assert_called_once_with()


def test_shutdown_without_update_controller():
    coordinator = Mock()
    coordinator._remote_post_updating_controller = None

    RemotePostEditingCoordinator.shutdown(coordinator)

    assert coordinator.mock_calls == []


@pytest.mark.parametrize(
    "shutting_down",
    [False, True],
)
def test_update_success_respects_shutdown(shutting_down):
    coordinator = Mock()
    coordinator._remote_post_updating_shutting_down = shutting_down
    coordinator._remote_post_update_succeeded = False

    RemotePostEditingCoordinator._on_remote_post_updated(coordinator)

    assert coordinator._remote_post_update_succeeded is not shutting_down


def test_late_update_error_does_not_modify_interface():
    coordinator = Mock()
    coordinator._remote_post_updating_shutting_down = True

    RemotePostEditingCoordinator._on_remote_post_update_error(
        coordinator,
        "Late remote error",
    )

    coordinator._remote_posts_panel.status_label.setText.assert_not_called()
    coordinator._remote_posts_panel.restore_editing.assert_not_called()
    coordinator._notify.assert_not_called()


def test_late_update_completion_does_not_modify_interface():
    coordinator = Mock()
    coordinator._remote_post_updating_shutting_down = True

    RemotePostEditingCoordinator._on_remote_post_update_finished(
        coordinator
    )

    coordinator._remote_posts.refresh.assert_not_called()
    coordinator._remote_posts_panel.restore_editing.assert_not_called()
    coordinator._remote_posts_panel.status_label.setText.assert_not_called()
    coordinator._sync_category_editing.assert_not_called()
    coordinator._notify.assert_not_called()


def test_update_controller_is_not_public():
    """The updating controller must remain owned by the coordinator."""
    assert not hasattr(RemotePostEditingCoordinator, "update_controller")
