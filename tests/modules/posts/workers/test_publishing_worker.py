"""Tests for the Qt publishing worker's completion signals."""

from unittest.mock import Mock

from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.workers.publishing_worker import PublishingWorker
from socialflow.modules.posts.services.errors import PublishingError


def test_worker_emits_publish_results(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())
    results = (object(),)
    service.execute.return_value = results
    worker = PublishingWorker(service, request)

    with qtbot.waitSignal(worker.finished, timeout=1000) as signal:
        worker.run()

    service.execute.assert_called_once_with(
        request,
        on_progress=worker.progress.emit,
    )
    assert signal.args == [results]


def test_worker_emits_safe_failure_message(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())
    service.execute.side_effect = PublishingError("Sensitive internal detail")
    worker = PublishingWorker(service, request)

    with qtbot.waitSignal(worker.failed, timeout=1000) as signal:
        worker.run()

    service.execute.assert_called_once_with(
        request,
        on_progress=worker.progress.emit,
    )
    assert signal.args == ["Publishing could not be completed."]

def test_worker_handles_missing_image_preparation(qtbot) -> None:
    from socialflow.modules.posts.services.errors import (
        ImagePreparationNotConfiguredError,
    )

    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    service.execute.side_effect = ImagePreparationNotConfiguredError(
        "Image preparation is not configured."
    )

    worker = PublishingWorker(service, request)

    with qtbot.waitSignal(worker.failed, timeout=1000) as signal:
        worker.run()

    assert signal.args == ["Publishing could not be completed."]

def test_worker_emits_progress_for_each_account(qtbot) -> None:
    """Forward each account result through the progress signal."""
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    first_result = object()
    second_result = object()
    results = (first_result, second_result)

    def execute(_request, *, on_progress):
        assert _request is request

        for result in results:
            on_progress(result)

        return results

    service.execute.side_effect = execute

    worker = PublishingWorker(service, request)
    progress_listener = Mock()

    worker.progress.connect(progress_listener)

    with qtbot.waitSignal(worker.finished, timeout=1000) as signal:
        worker.run()

    assert signal.args == [results]
    assert progress_listener.call_count == 2
    assert progress_listener.call_args_list[0].args == (first_result,)
    assert progress_listener.call_args_list[1].args == (second_result,)

def test_worker_handles_unexpected_exception(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    service.execute.side_effect = RuntimeError(
        "Sensitive unexpected failure"
    )

    worker = PublishingWorker(service, request)

    finished_listener = Mock()
    worker.finished.connect(finished_listener)

    with qtbot.waitSignal(worker.failed, timeout=1000) as signal:
        worker.run()

    service.execute.assert_called_once_with(
        request,
        on_progress=worker.progress.emit,
    )

    assert signal.args == ["Publishing could not be completed."]
    finished_listener.assert_not_called()

def test_worker_preserves_progress_before_unexpected_failure(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    def execute(_request, *, on_progress=None):
        assert _request is request
        assert callable(on_progress)

        on_progress("Publishing started")

        raise RuntimeError("Unexpected publishing failure")

    service.execute.side_effect = execute

    worker = PublishingWorker(service, request)

    progress_listener = Mock()
    finished_listener = Mock()

    worker.progress.connect(progress_listener)
    worker.finished.connect(finished_listener)

    with qtbot.waitSignal(worker.failed, timeout=1000) as signal:
        worker.run()

    progress_listener.assert_called_once_with("Publishing started")
    finished_listener.assert_not_called()

    assert signal.args == ["Publishing could not be completed."]
    service.execute.assert_called_once()


def test_worker_logs_unexpected_exception_safely(
    qtbot,
    caplog,
) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    service.execute.side_effect = RuntimeError(
        "Unexpected publishing failure: secret-token"
    )

    worker = PublishingWorker(service, request)

    with caplog.at_level("ERROR"):
        with qtbot.waitSignal(worker.failed, timeout=1000):
            worker.run()

    matching_records = [
        record
        for record in caplog.records
        if record.message.startswith("Background publishing failed:")
    ]

    assert len(matching_records) == 1

    record = matching_records[0]

    assert record.exc_info is None
    assert "secret-token" not in caplog.text
    assert "Unexpected publishing failure" not in caplog.text
    assert "RuntimeError" in record.message

def test_worker_does_not_expose_internal_error_details(qtbot) -> None:
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    sensitive_message = "Internal credential token: SECRET-12345"

    service.execute.side_effect = RuntimeError(sensitive_message)

    worker = PublishingWorker(service, request)

    with qtbot.waitSignal(worker.failed, timeout=1000) as signal:
        worker.run()

    assert signal.args == ["Publishing could not be completed."]
    assert sensitive_message not in signal.args[0]


def test_worker_success_signal_sequence() -> None:
    """Progress events precede one successful terminal event."""
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    first_result = object()
    second_result = object()
    results = (first_result, second_result)

    def execute(_request, *, on_progress):
        assert _request is request
        on_progress(first_result)
        on_progress(second_result)
        return results

    service.execute.side_effect = execute

    worker = PublishingWorker(service, request)
    events = []

    worker.progress.connect(
        lambda result: events.append(("progress", result))
    )
    worker.finished.connect(
        lambda result: events.append(("finished", result))
    )
    worker.failed.connect(
        lambda message: events.append(("failed", message))
    )

    worker.run()

    assert events == [
        ("progress", first_result),
        ("progress", second_result),
        ("finished", results),
    ]
    service.execute.assert_called_once()


def test_worker_failure_signal_sequence() -> None:
    """Progress events precede one failed terminal event."""
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    progress_result = object()

    def execute(_request, *, on_progress):
        assert _request is request
        on_progress(progress_result)
        raise RuntimeError("Sensitive publishing failure")

    service.execute.side_effect = execute

    worker = PublishingWorker(service, request)
    events = []

    worker.progress.connect(
        lambda result: events.append(("progress", result))
    )
    worker.finished.connect(
        lambda result: events.append(("finished", result))
    )
    worker.failed.connect(
        lambda message: events.append(("failed", message))
    )

    worker.run()

    assert events == [
        ("progress", progress_result),
        ("failed", "Publishing could not be completed."),
    ]
    service.execute.assert_called_once()


def test_worker_handles_progress_reporting_failure() -> None:
    """A failure after progress reporting produces one failure signal."""
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    progress_result = object()

    def execute(_request, *, on_progress):
        assert _request is request

        on_progress(progress_result)

        raise RuntimeError("Progress reporting failed")

    service.execute.side_effect = execute

    worker = PublishingWorker(service, request)
    events = []

    worker.progress.connect(
        lambda result: events.append(("progress", result))
    )
    worker.finished.connect(
        lambda results: events.append(("finished", results))
    )
    worker.failed.connect(
        lambda message: events.append(("failed", message))
    )

    worker.run()

    assert events == [
        ("progress", progress_result),
        ("failed", "Publishing could not be completed."),
    ]

    service.execute.assert_called_once()


def test_worker_immediate_failure_emits_no_progress() -> None:
    """An immediate service failure emits no progress or success."""
    service = Mock(spec=PublishPost)
    request = PublishRequest(post=Mock(), accounts=())

    service.execute.side_effect = RuntimeError(
        "Failure before publishing starts"
    )

    worker = PublishingWorker(service, request)
    events = []

    worker.progress.connect(
        lambda result: events.append(("progress", result))
    )
    worker.finished.connect(
        lambda results: events.append(("finished", results))
    )
    worker.failed.connect(
        lambda message: events.append(("failed", message))
    )

    worker.run()

    assert events == [
        ("failed", "Publishing could not be completed."),
    ]

    service.execute.assert_called_once()
    service.execute.assert_called_once()