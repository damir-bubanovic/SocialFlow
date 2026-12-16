"""PublishingController shutdown tests."""

from threading import Event
from unittest.mock import Mock
from socialflow.modules.posts.services.errors import PublishingError
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.controllers.publishing_controller import PublishingController

from tests.modules.posts.controllers.publishing_controller_helpers import create_request


def test_shutdown_during_active_publishing(
    qtbot,
    monkeypatch,
) -> None:
    from threading import Thread

    from PySide6.QtCore import QThread

    import socialflow.modules.posts.controllers.publishing_controller as controller_module

    service = Mock(spec=PublishPost)
    request = create_request()

    publishing_started = Event()
    release_publishing = Event()
    publishing_completed = Event()
    shutdown_wait_started = Event()

    results = (object(),)

    class ObservedThread(QThread):
        def wait(self, *args, **kwargs):
            shutdown_wait_started.set()
            return super().wait(*args, **kwargs)

    monkeypatch.setattr(
        controller_module,
        "QThread",
        ObservedThread,
    )

    def execute(_request, *, on_progress=None):
        assert _request is request
        assert callable(on_progress)
        publishing_started.set()

        if not release_publishing.wait(timeout=5):
            raise TimeoutError(
                "Publishing was not released."
            )

        publishing_completed.set()
        return results

    service.execute.side_effect = execute

    controller = PublishingController(service)

    finished_listener = Mock()
    result_listener = Mock()

    controller.finished.connect(finished_listener)
    controller.result_ready.connect(result_listener)

    controller.start(request)

    qtbot.waitUntil(
        publishing_started.is_set,
        timeout=3000,
    )

    assert controller.is_running

    active_thread = controller._thread
    assert active_thread is not None

    observations = []

    def release_after_shutdown_begins():
        try:
            if not shutdown_wait_started.wait(timeout=5):
                observations.append(
                    "Shutdown did not enter thread.wait()."
                )
                return

            observations.append(
                (
                    publishing_completed.is_set(),
                    active_thread.isRunning(),
                )
            )
        finally:
            release_publishing.set()

    helper = Thread(
        target=release_after_shutdown_begins,
        daemon=True,
    )

    try:
        helper.start()

        controller.shutdown()

        # Phase 21.9.16.3:
        # Shutdown must leave the controller fully cleaned up.
        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        release_publishing.set()
        helper.join(timeout=5)

    assert not helper.is_alive()
    assert observations == [(False, True)]

    assert shutdown_wait_started.is_set()
    assert publishing_completed.is_set()
    assert not active_thread.isRunning()

    qtbot.waitUntil(
        lambda: finished_listener.call_count == 1,
        timeout=3000,
    )

    controller.shutdown()

    assert finished_listener.call_count == 1
    assert controller._shutting_down is True

    controller.start(create_request())

    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    assert finished_listener.call_count == 1
    service.execute.assert_called_once()


def test_controller_rejects_start_after_shutdown() -> None:
    service = Mock(spec=PublishPost)
    service.execute.return_value = ()

    controller = PublishingController(service)

    controller.shutdown()

    controller.start(create_request())

    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    service.execute.assert_not_called()


def test_controller_shutdown_is_idempotent_after_completion(qtbot) -> None:
    service = Mock(spec=PublishPost)
    service.execute.return_value = (object(),)

    controller = PublishingController(service)

    finished_listener = Mock()
    controller.finished.connect(finished_listener)

    with qtbot.waitSignals(
        [controller.result_ready, controller.finished],
        timeout=3000,
        order="strict",
    ):
        controller.start(create_request())

    assert finished_listener.call_count == 1
    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    controller.shutdown()
    controller.shutdown()

    assert controller._shutting_down is True
    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None
    assert finished_listener.call_count == 1

    controller.start(create_request())

    assert not controller.is_running
    service.execute.assert_called_once()
    assert finished_listener.call_count == 1


def test_controller_shutdown_before_start() -> None:
    service = Mock(spec=PublishPost)
    controller = PublishingController(service)

    finished_listener = Mock()
    error_listener = Mock()
    result_listener = Mock()

    controller.finished.connect(finished_listener)
    controller.error_occurred.connect(error_listener)
    controller.result_ready.connect(result_listener)

    controller.shutdown()
    controller.shutdown()

    assert controller._shutting_down is True
    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    controller.start(create_request())

    assert not controller.is_running
    assert controller._thread is None
    assert controller._worker is None

    service.execute.assert_not_called()
    finished_listener.assert_not_called()
    error_listener.assert_not_called()
    result_listener.assert_not_called()


def test_controller_shutdown_is_idempotent_after_failure(qtbot) -> None:
    service = Mock(spec=PublishPost)
    service.execute.side_effect = RuntimeError(
        "Unexpected publishing failure"
    )

    controller = PublishingController(service)

    finished_listener = Mock()
    error_listener = Mock()
    result_listener = Mock()

    controller.finished.connect(finished_listener)
    controller.error_occurred.connect(error_listener)
    controller.result_ready.connect(result_listener)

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

    assert finished_listener.call_count == 1
    assert not controller.is_running

    controller.shutdown()
    controller.shutdown()

    assert controller._shutting_down is True
    assert controller._thread is None
    assert controller._worker is None

    assert finished_listener.call_count == 1
    assert error_listener.call_count == 1

    controller.start(create_request())

    service.execute.assert_called_once()
    assert not controller.is_running
    assert finished_listener.call_count == 1


def test_shutdown_during_active_publishing_failure(qtbot):
    """Shutdown cleans up an active worker that subsequently fails."""
    from threading import Event, Thread

    service = Mock(spec=PublishPost)
    request = create_request()

    started = Event()
    release = Event()

    def execute(_request, *, on_progress):
        assert _request is request
        assert callable(on_progress)

        started.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Test worker was not released.")

        raise PublishingError("Simulated publishing failure")

    service.execute.side_effect = execute

    controller = PublishingController(service)

    finished_listener = Mock()
    controller.finished.connect(finished_listener)

    controller.start(request)

    assert started.wait(timeout=3)
    assert controller.is_running

    # Release the worker while shutdown is waiting for it.
    def release_worker():
        release.set()

    helper = Thread(target=release_worker, daemon=True)

    try:
        helper.start()
        controller.shutdown()
        helper.join(timeout=3)

        assert not helper.is_alive()
        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None
        assert controller._shutting_down is True

        qtbot.waitUntil(
            lambda: finished_listener.call_count == 1,
            timeout=3000,
        )

        # A queued thread-finished notification must not
        # cause a second completion.
        qtbot.wait(50)

        assert finished_listener.call_count == 1

        controller.start(create_request())

        assert not controller.is_running
        service.execute.assert_called_once()
    finally:
        release.set()
        controller.shutdown()


def test_repeated_shutdown_emits_finished_only_once(qtbot):
    """Repeated shutdown must not duplicate completion notifications."""
    service = Mock(spec=PublishPost)
    controller = PublishingController(service)

    finished_listener = Mock()
    controller.finished.connect(finished_listener)

    request = create_request()
    service.execute.return_value = ()

    try:
        with qtbot.waitSignal(controller.finished, timeout=3000):
            controller.start(request)

        assert finished_listener.call_count == 1
        assert not controller.is_running

        controller.shutdown()
        controller.shutdown()

        qtbot.wait(50)

        assert finished_listener.call_count == 1
        assert controller._thread is None
        assert controller._worker is None
    finally:
        controller.shutdown()


def test_delayed_thread_finished_after_shutdown_is_ignored(qtbot):
    """A delayed cleanup callback must not emit finished twice."""
    service = Mock(spec=PublishPost)
    controller = PublishingController(service)

    finished_listener = Mock()
    controller.finished.connect(finished_listener)

    request = create_request()
    service.execute.return_value = ()

    try:
        with qtbot.waitSignal(controller.finished, timeout=3000):
            controller.start(request)

        assert finished_listener.call_count == 1

        controller.shutdown()

        # Simulate a delayed thread-finished notification.
        controller._on_thread_finished()

        qtbot.wait(50)

        assert finished_listener.call_count == 1
        assert controller._thread is None
        assert controller._worker is None
        assert not controller.is_running
    finally:
        controller.shutdown()


def test_shutdown_suppresses_queued_publishing_signals(qtbot) -> None:
    """Worker signals queued before shutdown must not reach subscribers afterward."""
    service = Mock(spec=PublishPost)
    request = create_request()

    execution_complete = Event()
    progress_result = object()
    results = (progress_result,)

    def execute(_request, *, on_progress):
        assert _request is request

        on_progress(progress_result)
        execution_complete.set()

        return results

    service.execute.side_effect = execute

    controller = PublishingController(service)

    progress_listener = Mock()
    results_listener = Mock()
    error_listener = Mock()

    controller.progress.connect(progress_listener)
    controller.result_ready.connect(results_listener)
    controller.error_occurred.connect(error_listener)

    try:
        controller.start(request)

        # Wait using a threading event, without pumping Qt events.
        assert execution_complete.wait(timeout=3)

        # Shutdown before queued cross-thread signals are processed.
        controller.shutdown()

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

        # Deliver any pending Qt events.
        qtbot.wait(100)

        progress_listener.assert_not_called()
        results_listener.assert_not_called()
        error_listener.assert_not_called()

        service.execute.assert_called_once()
    finally:
        controller.shutdown()


def test_shutdown_suppresses_queued_publishing_error(qtbot) -> None:
    """An error queued before shutdown must not reach subscribers afterward."""
    service = Mock(spec=PublishPost)
    request = create_request()

    execution_complete = Event()

    def execute(_request, *, on_progress):
        assert _request is request
        assert callable(on_progress)

        execution_complete.set()
        raise RuntimeError("Simulated publishing failure")

    service.execute.side_effect = execute

    controller = PublishingController(service)

    progress_listener = Mock()
    results_listener = Mock()
    error_listener = Mock()

    controller.progress.connect(progress_listener)
    controller.result_ready.connect(results_listener)
    controller.error_occurred.connect(error_listener)

    try:
        controller.start(request)

        assert execution_complete.wait(timeout=3)

        # Allow the worker to finish without processing queued UI events.
        controller.shutdown()

        qtbot.wait(100)

        progress_listener.assert_not_called()
        results_listener.assert_not_called()
        error_listener.assert_not_called()

        assert not controller.is_running
        service.execute.assert_called_once()
    finally:
        controller.shutdown()
