"""Independent tests for WordPress tag preparation coordination."""

from unittest.mock import Mock

import pytest

from socialflow.modules.posts.controllers.wordpress_tag_preparation_coordinator import (
    WordPressTagPreparationCoordinator,
)


@pytest.mark.parametrize("shutting_down", [False, True])
def test_is_shutting_down(shutting_down):
    coordinator = Mock()
    coordinator._wordpress_preparation_shutting_down = shutting_down

    descriptor = WordPressTagPreparationCoordinator.is_shutting_down

    assert descriptor.fget(coordinator) is shutting_down
    assert descriptor.fset is None


@pytest.mark.parametrize("pending", [False, True])
def test_has_pending_request(pending):
    coordinator = Mock()
    coordinator._pending_publish_request = object() if pending else None

    descriptor = WordPressTagPreparationCoordinator.has_pending_request

    assert descriptor.fget(coordinator) is pending
    assert descriptor.fset is None


@pytest.mark.parametrize(
    ("property_name", "attribute_name"),
    [
        ("is_preparing", "_wordpress_tag_preparation_controller"),
        ("is_creating", "_wordpress_tag_creation_controller"),
    ],
)
@pytest.mark.parametrize(
    ("available", "running", "expected"),
    [
        (False, False, False),
        (True, False, False),
        (True, True, True),
    ],
)
def test_worker_status(
    property_name,
    attribute_name,
    available,
    running,
    expected,
):
    coordinator = Mock()

    setattr(
        coordinator,
        attribute_name,
        Mock(is_running=running) if available else None,
    )

    descriptor = getattr(
        WordPressTagPreparationCoordinator,
        property_name,
    )

    assert descriptor.fget(coordinator) is expected
    assert descriptor.fset is None


def test_prepare_shutdown_discards_pending_work():
    coordinator = Mock()
    coordinator._wordpress_preparation_shutting_down = False
    coordinator._pending_publish_request = object()
    coordinator._pending_wordpress_accounts = [object(), object()]

    WordPressTagPreparationCoordinator.prepare_shutdown(coordinator)

    assert coordinator._wordpress_preparation_shutting_down is True
    assert coordinator._pending_publish_request is None
    assert coordinator._pending_wordpress_accounts == []


@pytest.mark.parametrize(
    ("method_name", "attribute_name", "other_attribute"),
    [
        (
            "shutdown_preparation",
            "_wordpress_tag_preparation_controller",
            "_wordpress_tag_creation_controller",
        ),
        (
            "shutdown_creation",
            "_wordpress_tag_creation_controller",
            "_wordpress_tag_preparation_controller",
        ),
    ],
)
@pytest.mark.parametrize("available", [False, True])
def test_worker_shutdown_is_independent(
    method_name,
    attribute_name,
    other_attribute,
    available,
):
    coordinator = Mock()
    controller = Mock()

    setattr(
        coordinator,
        attribute_name,
        controller if available else None,
    )

    method = getattr(
        WordPressTagPreparationCoordinator,
        method_name,
    )

    method(coordinator)

    if available:
        controller.shutdown.assert_called_once_with()
    else:
        controller.shutdown.assert_not_called()

    getattr(
        coordinator,
        other_attribute,
    ).shutdown.assert_not_called()


@pytest.mark.parametrize("retry_available", [False, True])
def test_cancellation_clears_state_and_restores_controls(retry_available):
    coordinator = Mock()

    coordinator._pending_publish_request = object()
    coordinator._pending_wordpress_accounts = [object()]
    coordinator._approved_wordpress_tag_plans = {"account": object()}
    coordinator._preparing_wordpress_account = object()
    coordinator._wordpress_tag_creation_completed = True
    coordinator._wordpress_tag_creation_failed = True

    coordinator._build_failed_retry_request.return_value = (
        object() if retry_available else None
    )

    WordPressTagPreparationCoordinator._cancel_wordpress_tag_preparation(
        coordinator
    )

    assert coordinator._pending_publish_request is None
    assert coordinator._pending_wordpress_accounts == []
    assert coordinator._approved_wordpress_tag_plans == {}
    assert coordinator._preparing_wordpress_account is None
    assert coordinator._wordpress_tag_creation_completed is False
    assert coordinator._wordpress_tag_creation_failed is False

    coordinator._set_publishing_busy.assert_called_once_with(False)

    coordinator._retry_failed_button.setEnabled.assert_called_once_with(
        retry_available
    )

    coordinator._start_publishing.assert_not_called()


@pytest.mark.parametrize(
    "method_name",
    [
        "_on_wordpress_tag_preparation_finished",
        "_on_wordpress_tag_creation_finished",
    ],
)
def test_late_completion_during_shutdown_cannot_resume_work(method_name):
    coordinator = Mock()
    coordinator._wordpress_preparation_shutting_down = True

    method = getattr(
        WordPressTagPreparationCoordinator,
        method_name,
    )

    method(coordinator)

    coordinator._continue_wordpress_tag_preparation.assert_not_called()
    coordinator._start_publishing.assert_not_called()
    coordinator._cancel_wordpress_tag_preparation.assert_not_called()
    coordinator._wordpress_tag_creation_controller.start.assert_not_called()


def test_late_creation_success_during_shutdown_is_ignored():
    coordinator = Mock()
    coordinator._wordpress_preparation_shutting_down = True
    coordinator._wordpress_tag_creation_completed = False

    WordPressTagPreparationCoordinator._on_wordpress_tags_created(
        coordinator,
        (),
    )

    assert coordinator._wordpress_tag_creation_completed is False
