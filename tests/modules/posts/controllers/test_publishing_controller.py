"""PublishingController basic tests."""

from threading import Event
from unittest.mock import Mock
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.controllers.publishing_controller import PublishingController

from tests.modules.posts.controllers.publishing_controller_helpers import create_request


def test_controller_returns_results(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = create_request()
    results = (object(),)
    service.execute.return_value = results

    controller = PublishingController(service)
    listener = Mock()
    controller.result_ready.connect(listener)

    with qtbot.waitSignals(
        [controller.result_ready, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(request)

    service.execute.assert_called_once()
    args, kwargs = service.execute.call_args

    assert args == (request,)
    assert callable(kwargs["on_progress"])
    listener.assert_called_once_with(results)
    assert not controller.is_running


def test_controller_reports_publishing_error(qtbot) -> None:
    service = Mock(spec=PublishPost)
    service.execute.side_effect = PublishingError(
        "Sensitive internal detail"
    )

    controller = PublishingController(service)
    listener = Mock()
    controller.error_occurred.connect(listener)

    with qtbot.waitSignals(
        [controller.error_occurred, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(create_request())

    listener.assert_called_once_with(
        "Publishing could not be completed."
    )
    assert not controller.is_running


def test_controller_prevents_concurrent_publishing(qtbot) -> None:
    """Reject overlapping publishing without disrupting the active job."""
    service = Mock(spec=PublishPost)

    started = Event()
    release = Event()

    first_request = create_request()
    second_request = create_request()
    results = (object(),)

    def execute(_request, *, on_progress=None):
        assert _request is first_request
        assert callable(on_progress)

        started.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Test worker was not released.")

        return results

    service.execute.side_effect = execute

    controller = PublishingController(service)

    result_listener = Mock()
    error_listener = Mock()
    finished_listener = Mock()

    controller.result_ready.connect(result_listener)
    controller.error_occurred.connect(error_listener)
    controller.finished.connect(finished_listener)

    try:
        controller.start(first_request)

        assert started.wait(timeout=3)
        assert controller.is_running

        # The second request must not start another worker.
        controller.start(second_request)

        assert service.execute.call_count == 1
        assert controller.is_running

        # The original operation must still complete normally.
        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=5000,
            order="strict",
        ):
            release.set()

        result_listener.assert_called_once_with(results)
        error_listener.assert_not_called()
        finished_listener.assert_called_once_with()

        service.execute.assert_called_once()
        args, kwargs = service.execute.call_args

        assert args == (first_request,)
        assert callable(kwargs["on_progress"])

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        release.set()
        controller.shutdown()


def test_controller_forwards_publishing_progress(qtbot) -> None:
    """Forward individual publishing results before completion."""
    service = Mock(spec=PublishPost)
    request = create_request()

    first_result = object()
    second_result = object()
    results = (first_result, second_result)

    def execute(_request, *, on_progress):
        assert _request is request

        for result in results:
            on_progress(result)

        return results

    service.execute.side_effect = execute

    controller = PublishingController(service)
    progress_listener = Mock()

    controller.progress.connect(progress_listener)

    with qtbot.waitSignals(
        [controller.progress, controller.progress, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(request)

    assert progress_listener.call_count == 2
    assert progress_listener.call_args_list[0].args == (first_result,)
    assert progress_listener.call_args_list[1].args == (second_result,)
    assert not controller.is_running


def test_controller_handles_unexpected_publishing_exception(qtbot) -> None:
    service = Mock(spec=PublishPost)
    service.execute.side_effect = RuntimeError(
        "Unexpected internal publishing failure"
    )

    controller = PublishingController(service)
    error_listener = Mock()

    controller.error_occurred.connect(error_listener)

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

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()
