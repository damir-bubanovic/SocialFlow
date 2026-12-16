"""PublishingController signals tests."""

from unittest.mock import Mock
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.controllers.publishing_controller import PublishingController

from tests.modules.posts.controllers.publishing_controller_helpers import create_request


def test_controller_preserves_progress_before_publishing_failure(
    qtbot,
) -> None:
    """Report completed progress before a later publishing failure."""
    service = Mock(spec=PublishPost)
    request = create_request()

    completed_result = object()

    def execute(_request, *, on_progress):
        assert _request is request
        assert callable(on_progress)

        on_progress(completed_result)

        raise PublishingError("Sensitive internal detail.")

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
            controller.start(request)

        progress_listener.assert_called_once_with(completed_result)
        result_listener.assert_not_called()
        error_listener.assert_called_once_with(
            "Publishing could not be completed."
        )
        finished_listener.assert_called_once_with()

        service.execute.assert_called_once()

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()


def test_consecutive_requests_preserve_result_finished_order(qtbot):
    """Each request delivers its result before its finished signal."""
    service = Mock(spec=PublishPost)

    first_request = create_request()
    second_request = create_request()

    first_results = (object(),)
    second_results = (object(),)

    def execute(request, *, on_progress=None):
        """Return results for the requested publishing operation."""
        _ = on_progress

        if request is first_request:
            return first_results

        if request is second_request:
            return second_results

        raise AssertionError("Unexpected publishing request")

    service.execute.side_effect = execute

    controller = PublishingController(service)
    events = []

    controller.result_ready.connect(
        lambda results: events.append(("results", results))
    )
    controller.finished.connect(
        lambda: events.append(("finished", None))
    )

    try:
        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(first_request)

        assert not controller.is_running

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(second_request)

        assert events == [
            ("results", first_results),
            ("finished", None),
            ("results", second_results),
            ("finished", None),
        ]

        assert service.execute.call_count == 2
        assert not controller.is_running
    finally:
        controller.shutdown()


def test_consecutive_requests_preserve_progress_result_finished_order(qtbot):
    """Progress and results from each request precede its completion."""
    service = Mock(spec=PublishPost)

    first_request = create_request()
    second_request = create_request()

    first_progress = object()
    second_progress = object()

    first_results = (first_progress,)
    second_results = (second_progress,)

    def execute(request, *, on_progress):
        if request is first_request:
            on_progress(first_progress)
            return first_results

        if request is second_request:
            on_progress(second_progress)
            return second_results

        raise AssertionError("Unexpected publishing request")

    service.execute.side_effect = execute

    controller = PublishingController(service)
    events = []

    controller.progress.connect(
        lambda result: events.append(("progress", result))
    )
    controller.result_ready.connect(
        lambda results: events.append(("results", results))
    )
    controller.finished.connect(
        lambda: events.append(("finished", None))
    )

    try:
        with qtbot.waitSignals(
            [
                controller.progress,
                controller.result_ready,
                controller.finished,
            ],
            timeout=3000,
            order="strict",
        ):
            controller.start(first_request)

        assert not controller.is_running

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

        assert events == [
            ("progress", first_progress),
            ("results", first_results),
            ("finished", None),
            ("progress", second_progress),
            ("results", second_results),
            ("finished", None),
        ]

        assert service.execute.call_count == 2
    finally:
        controller.shutdown()


def test_failed_request_then_success_preserves_signal_order(qtbot):
    """A failed request completes before the next request starts."""
    service = Mock(spec=PublishPost)

    first_request = create_request()
    second_request = create_request()

    second_results = (object(),)

    def execute(request, *, on_progress):
        assert callable(on_progress)

        if request is first_request:
            raise RuntimeError("Simulated publishing failure")

        if request is second_request:
            return second_results

        raise AssertionError("Unexpected publishing request")

    service.execute.side_effect = execute

    controller = PublishingController(service)
    events = []

    controller.error_occurred.connect(
        lambda message: events.append(("error", message))
    )
    controller.result_ready.connect(
        lambda results: events.append(("results", results))
    )
    controller.finished.connect(
        lambda: events.append(("finished", None))
    )

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(first_request)

        assert not controller.is_running

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(second_request)

        assert events == [
            ("error", "Publishing could not be completed."),
            ("finished", None),
            ("results", second_results),
            ("finished", None),
        ]

        assert service.execute.call_count == 2
        assert not controller.is_running
    finally:
        controller.shutdown()


def test_normal_publishing_forwards_signals_without_shutdown(qtbot) -> None:
    """Normal publishing forwards progress and results before completion."""
    service = Mock(spec=PublishPost)
    request = create_request()

    progress_result = object()
    results = (progress_result,)

    def execute(_request, *, on_progress):
        assert _request is request
        on_progress(progress_result)
        return results

    service.execute.side_effect = execute

    controller = PublishingController(service)
    events = []

    controller.progress.connect(
        lambda result: events.append(("progress", result))
    )
    controller.result_ready.connect(
        lambda result: events.append(("results", result))
    )
    controller.error_occurred.connect(
        lambda message: events.append(("error", message))
    )
    controller.finished.connect(
        lambda: events.append(("finished", None))
    )

    try:
        with qtbot.waitSignals(
            [
                controller.progress,
                controller.result_ready,
                controller.finished,
            ],
            timeout=3000,
            order="strict",
        ):
            controller.start(request)

        assert events == [
            ("progress", progress_result),
            ("results", results),
            ("finished", None),
        ]

        assert not controller.is_running
        service.execute.assert_called_once()
    finally:
        controller.shutdown()


def test_starting_next_request_from_finished_preserves_signal_boundaries(
    qtbot,
) -> None:
    """Starting B from A's completion must preserve both signal sequences."""
    service = Mock(spec=PublishPost)

    first_request = create_request()
    second_request = create_request()

    first_progress = object()
    second_progress = object()

    first_results = (first_progress,)
    second_results = (second_progress,)

    def execute(request, *, on_progress):
        if request is first_request:
            on_progress(first_progress)
            return first_results

        if request is second_request:
            on_progress(second_progress)
            return second_results

        raise AssertionError("Unexpected publishing request")

    service.execute.side_effect = execute

    controller = PublishingController(service)
    events = []
    completed = []

    controller.progress.connect(
        lambda result: events.append(("progress", result))
    )
    controller.result_ready.connect(
        lambda results: events.append(("results", results))
    )
    controller.error_occurred.connect(
        lambda message: events.append(("error", message))
    )

    def on_finished():
        completed.append(True)
        events.append(("finished", len(completed)))

        if len(completed) == 1:
            assert not controller.is_running
            controller.start(second_request)

    controller.finished.connect(on_finished)

    try:
        controller.start(first_request)

        qtbot.waitUntil(
            lambda: len(completed) == 2,
            timeout=5000,
        )

        assert events == [
            ("progress", first_progress),
            ("results", first_results),
            ("finished", 1),
            ("progress", second_progress),
            ("results", second_results),
            ("finished", 2),
        ]

        assert service.execute.call_count == 2
        assert not controller.is_running
    finally:
        controller.shutdown()
