"""Independent tests for remote post lifecycle coordination."""

from unittest.mock import Mock

import pytest

from socialflow.modules.posts.controllers.remote_post_lifecycle_coordinator import (
    RemotePostLifecycleCoordinator,
)


@pytest.mark.parametrize("operation", ["trashing", "restoring"])
@pytest.mark.parametrize("running", [None, False, True])
def test_operation_status_reflects_controller_state(
    operation,
    running,
):
    coordinator = Mock()
    controller = None

    if running is not None:
        controller = Mock()
        controller.is_running = running

    setattr(
        coordinator,
        f"_remote_post_{operation}_controller",
        controller,
    )

    descriptor = getattr(
        RemotePostLifecycleCoordinator,
        f"is_{operation}",
    )

    assert descriptor.fget(coordinator) is bool(running)
    assert descriptor.fset is None


def test_prepare_shutdown_blocks_both_operations():
    coordinator = Mock()
    coordinator._remote_post_trashing_shutting_down = False
    coordinator._remote_post_restoring_shutting_down = False

    RemotePostLifecycleCoordinator.prepare_shutdown(coordinator)

    assert coordinator._remote_post_trashing_shutting_down is True
    assert coordinator._remote_post_restoring_shutting_down is True


@pytest.mark.parametrize(
    "operation, other_operation",
    [
        ("trashing", "restoring"),
        ("restoring", "trashing"),
    ],
)
def test_shutdown_stops_only_requested_controller(
    operation,
    other_operation,
):
    coordinator = Mock()

    shutdown = getattr(
        RemotePostLifecycleCoordinator,
        f"shutdown_{operation}",
    )

    shutdown(coordinator)

    controller = getattr(
        coordinator,
        f"_remote_post_{operation}_controller",
    )

    other_controller = getattr(
        coordinator,
        f"_remote_post_{other_operation}_controller",
    )

    controller.shutdown.assert_called_once_with()
    other_controller.shutdown.assert_not_called()


@pytest.mark.parametrize("operation", ["trashing", "restoring"])
def test_shutdown_without_controller(operation):
    coordinator = Mock()

    setattr(
        coordinator,
        f"_remote_post_{operation}_controller",
        None,
    )

    shutdown = getattr(
        RemotePostLifecycleCoordinator,
        f"shutdown_{operation}",
    )

    shutdown(coordinator)

    assert coordinator.mock_calls == []


@pytest.mark.parametrize(
    "operation, callback",
    [
        ("trashing", "_on_remote_post_trashed"),
        ("restoring", "_on_remote_post_restored"),
    ],
)
@pytest.mark.parametrize("shutting_down", [False, True])
def test_success_callback_respects_shutdown(
    operation,
    callback,
    shutting_down,
):
    coordinator = Mock()

    setattr(
        coordinator,
        f"_remote_post_{operation}_shutting_down",
        shutting_down,
    )

    succeeded_attribute = (
        f"_remote_post_{operation}_succeeded"
    )

    setattr(coordinator, succeeded_attribute, False)

    getattr(
        RemotePostLifecycleCoordinator,
        callback,
    )(coordinator)

    assert (
        getattr(coordinator, succeeded_attribute)
        is not shutting_down
    )
