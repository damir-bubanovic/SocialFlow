"""Independent tests for publishing workflow coordination."""

from unittest.mock import Mock

import pytest

from socialflow.modules.posts.controllers.publishing_coordinator import (
    PublishingCoordinator,
)


@pytest.fixture
def coordinator():
    instance = Mock(spec=PublishingCoordinator)

    instance._publishing_controller = Mock()
    instance._publishing_controller.is_running = False

    preparation = Mock()
    preparation.is_shutting_down = False
    preparation.has_pending_request = False
    preparation.is_preparing = False
    preparation.is_creating = False

    instance._get_wordpress_tag_preparation = Mock(
        return_value=preparation
    )

    instance._last_publish_request = Mock()
    instance._last_publish_results = (Mock(),)
    instance._publishing_completed = 2
    instance._publishing_total = 3

    instance._retry_failed_button = Mock()
    instance._publish_status = Mock()
    instance._set_publishing_busy = Mock()
    instance._refresh_recent_publications = Mock()
    instance._emit_notification = Mock()

    return instance


@pytest.mark.parametrize("running", [False, True])
def test_is_running_reports_controller_state(coordinator, running):
    coordinator._publishing_controller.is_running = running

    assert (
        PublishingCoordinator.is_running.fget(coordinator)
        is running
    )


def test_idle_workflow_is_not_busy(coordinator):
    assert PublishingCoordinator.is_busy(coordinator) is False


@pytest.mark.parametrize(
    "attribute",
    [
        "is_shutting_down",
        "has_pending_request",
        "is_preparing",
        "is_creating",
    ],
)
def test_wordpress_activity_blocks_publishing(coordinator, attribute):
    preparation = coordinator._get_wordpress_tag_preparation()

    setattr(preparation, attribute, True)

    assert PublishingCoordinator.is_busy(coordinator) is True


def test_running_publishing_controller_blocks_workflow(coordinator):
    coordinator._publishing_controller.is_running = True

    assert PublishingCoordinator.is_busy(coordinator) is True


def test_invalidate_retry_clears_owned_state(coordinator):
    PublishingCoordinator.invalidate_retry(coordinator)

    assert coordinator._last_publish_request is None
    assert coordinator._last_publish_results == ()

    coordinator._retry_failed_button.setEnabled.assert_called_once_with(
        False
    )


@pytest.mark.parametrize("handler", ["publish", "retry_failed"])
def test_busy_workflow_preserves_retry_context(coordinator, handler):
    original_request = coordinator._last_publish_request
    original_results = coordinator._last_publish_results

    coordinator.is_busy.return_value = True

    if handler == "publish":
        PublishingCoordinator.publish(coordinator, Mock())
    else:
        PublishingCoordinator.retry_failed(coordinator)

    assert coordinator._last_publish_request is original_request
    assert coordinator._last_publish_results is original_results

    coordinator.build_failed_retry_request.assert_not_called()

    coordinator._get_wordpress_tag_preparation.assert_not_called()


def test_retry_without_eligible_request_preserves_context(coordinator):
    original_request = coordinator._last_publish_request
    original_results = coordinator._last_publish_results

    coordinator.is_busy.return_value = False
    coordinator.build_failed_retry_request.return_value = None

    PublishingCoordinator.retry_failed(coordinator)

    assert coordinator._last_publish_request is original_request
    assert coordinator._last_publish_results is original_results

    coordinator._get_wordpress_tag_preparation.assert_not_called()


@pytest.mark.parametrize("handler", ["publish", "retry_failed"])
def test_request_context_is_updated_before_preparation(
    coordinator,
    handler,
):
    request = Mock()
    preparation = coordinator._get_wordpress_tag_preparation()

    coordinator.is_busy.return_value = False
    coordinator.build_failed_retry_request.return_value = request

    def verify_context(received):
        assert received is request
        assert coordinator._last_publish_request is request
        assert coordinator._last_publish_results == ()

    preparation.begin.side_effect = verify_context

    if handler == "publish":
        PublishingCoordinator.publish(coordinator, request)
    else:
        PublishingCoordinator.retry_failed(coordinator)

    preparation.begin.assert_called_once_with(request)


@pytest.mark.parametrize(
    "handler,args",
    [
        ("_on_publish_progress", (object(),)),
        ("_on_publish_results", ((),)),
        ("_on_publish_error", ("Delayed error",)),
        ("_on_publishing_finished", ()),
    ],
)
def test_late_worker_callbacks_are_ignored(
    coordinator,
    handler,
    args,
):
    preparation = coordinator._get_wordpress_tag_preparation()
    preparation.is_shutting_down = True

    original_request = coordinator._last_publish_request
    original_results = coordinator._last_publish_results
    original_completed = coordinator._publishing_completed
    original_total = coordinator._publishing_total

    getattr(PublishingCoordinator, handler)(coordinator, *args)

    assert coordinator._last_publish_request is original_request
    assert coordinator._last_publish_results is original_results
    assert coordinator._publishing_completed == original_completed
    assert coordinator._publishing_total == original_total

    assert not coordinator._publish_status.mock_calls
    assert not coordinator._retry_failed_button.mock_calls

    coordinator._set_publishing_busy.assert_not_called()
    coordinator._refresh_recent_publications.assert_not_called()
    coordinator._emit_notification.assert_not_called()


def test_active_completion_restores_publishing_controls(coordinator):
    PublishingCoordinator._on_publishing_finished(coordinator)

    coordinator._set_publishing_busy.assert_called_once_with(False)


def test_shutdown_delegates_to_publishing_controller(coordinator):
    PublishingCoordinator.shutdown(coordinator)

    coordinator._publishing_controller.shutdown.assert_called_once_with()
