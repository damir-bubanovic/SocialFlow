"""PublishingController recovery tests."""

from unittest.mock import Mock
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.controllers.publishing_controller import PublishingController

from tests.modules.posts.controllers.publishing_controller_helpers import create_request


def test_controller_can_start_again_after_completion(qtbot) -> None:
    service = Mock(spec=PublishPost)
    service.execute.return_value = ()

    controller = PublishingController(service)

    finished_listener = Mock()
    result_listener = Mock()

    controller.finished.connect(finished_listener)
    controller.result_ready.connect(result_listener)

    first_request = create_request()
    second_request = create_request()

    with qtbot.waitSignals(
        [controller.result_ready, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(first_request)

    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    with qtbot.waitSignals(
        [controller.result_ready, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(second_request)

    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    assert service.execute.call_count == 2
    assert service.execute.call_args_list[0].args == (
        first_request,
    )
    assert service.execute.call_args_list[1].args == (
        second_request,
    )

    assert finished_listener.call_count == 2
    assert result_listener.call_count == 2


def test_controller_can_start_again_after_failure(qtbot) -> None:
    service = Mock(spec=PublishPost)

    results = (object(),)
    service.execute.side_effect = [
        RuntimeError("Unexpected publishing failure"),
        results,
    ]

    controller = PublishingController(service)

    error_listener = Mock()
    result_listener = Mock()
    finished_listener = Mock()

    controller.error_occurred.connect(error_listener)
    controller.result_ready.connect(result_listener)
    controller.finished.connect(finished_listener)

    first_request = create_request()
    second_request = create_request()

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(first_request)

        error_listener.assert_called_once_with(
            "Publishing could not be completed."
        )
        result_listener.assert_not_called()

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(second_request)

        result_listener.assert_called_once_with(results)
        error_listener.assert_called_once()

        assert finished_listener.call_count == 2
        assert service.execute.call_count == 2

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()


def test_controller_can_start_again_after_publishing_error(qtbot) -> None:
    service = Mock(spec=PublishPost)

    results = (object(),)
    service.execute.side_effect = [
        PublishingError("WordPress publishing failed"),
        results,
    ]

    controller = PublishingController(service)

    error_listener = Mock()
    result_listener = Mock()
    finished_listener = Mock()

    controller.error_occurred.connect(error_listener)
    controller.result_ready.connect(result_listener)
    controller.finished.connect(finished_listener)

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(create_request())

        error_listener.assert_called_once_with(
            "Publishing could not be completed."
        )
        result_listener.assert_not_called()

        assert not controller.is_running

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(create_request())

        result_listener.assert_called_once_with(results)

        assert service.execute.call_count == 2
        assert finished_listener.call_count == 2
        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()


def test_controller_can_retry_after_partial_publishing_failure(
    qtbot,
) -> None:
    """A partial failure must not contaminate a successful retry."""
    service = Mock(spec=PublishPost)

    first_request = create_request()
    second_request = create_request()

    first_progress = object()
    retry_progress = object()
    retry_results = (retry_progress,)

    def execute(request, *, on_progress):
        if request is first_request:
            on_progress(first_progress)
            raise PublishingError("Sensitive internal detail.")

        assert request is second_request
        on_progress(retry_progress)
        return retry_results

    service.execute.side_effect = execute

    controller = PublishingController(service)

    progress_listener = Mock()
    result_listener = Mock()
    error_listener = Mock()
    finished_listener = Mock()

    controller.progress.connect(progress_listener)
    controller.result_ready.connect(result_listener)
    controller.error_occurred.connect(error_listener)
    controller.finished.connect(finished_listener)

    try:
        with qtbot.waitSignals(
            [
                controller.progress,
                controller.error_occurred,
                controller.finished,
            ],
            timeout=3000,
            order="strict",
        ):
            controller.start(first_request)

        progress_listener.assert_called_once_with(first_progress)
        error_listener.assert_called_once_with(
            "Publishing could not be completed."
        )
        result_listener.assert_not_called()
        assert finished_listener.call_count == 1

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

        with qtbot.waitSignals(
            [
                controller.progress,
                controller.result_ready,
                controller.finished,
            ],
            timeout=3000,
            order="strict",
        ):
            controller.start(second_request)

        assert progress_listener.call_count == 2
        assert progress_listener.call_args_list[0].args == (
            first_progress,
        )
        assert progress_listener.call_args_list[1].args == (
            retry_progress,
        )

        result_listener.assert_called_once_with(retry_results)
        error_listener.assert_called_once()
        assert finished_listener.call_count == 2
        assert service.execute.call_count == 2

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()
