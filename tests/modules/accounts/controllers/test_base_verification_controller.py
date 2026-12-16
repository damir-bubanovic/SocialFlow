"""Regression tests for shared verification controller lifecycle."""

from importlib import import_module
from unittest.mock import Mock, call

import pytest
from PySide6.QtCore import QObject, QThread
from PySide6.QtTest import QSignalSpy

from socialflow.modules.accounts.controllers.base_verification_controller import (
    BaseVerificationController,
)


PROVIDERS = (
    ("facebook", "Facebook"),
    ("instagram", "Instagram"),
    ("wordpress", "WordPress"),
)


@pytest.fixture(params=PROVIDERS, ids=[
    "facebook",
    "instagram",
    "wordpress",
])
def controller_context(request, qapp, monkeypatch):
    key, provider = request.param

    module = import_module(
        f"socialflow.modules.accounts.controllers."
        f"{key}_verification_controller"
    )

    controller_class = getattr(
        module,
        provider + "VerificationController",
    )

    verifier = Mock()
    account = Mock()
    parent = QObject()

    thread = Mock()
    worker = Mock()

    thread_factory = Mock(return_value=thread)
    worker_factory = Mock(return_value=worker)

    monkeypatch.setattr(module, "QThread", thread_factory)

    monkeypatch.setattr(
        module,
        provider + "VerificationWorker",
        worker_factory,
    )

    controller = controller_class(verifier, parent)

    return (
        controller,
        verifier,
        account,
        parent,
        thread,
        worker,
        thread_factory,
        worker_factory,
    )


def test_controller_inherits_shared_lifecycle(controller_context):
    controller, *_ = controller_context

    assert isinstance(controller, BaseVerificationController)
    assert isinstance(controller, QObject)

    for name in (
        "start",
        "shutdown",
        "is_running",
        "_on_thread_finished",
    ):
        assert getattr(type(controller), name) is getattr(
            BaseVerificationController,
            name,
        )


def test_initial_state_and_parent_ownership(controller_context):
    controller, verifier, _, parent, *_ = controller_context

    assert controller.parent() is parent
    assert controller._verifier is verifier
    assert controller._thread is None
    assert controller._worker is None
    assert not controller.is_running


def test_start_creates_provider_dependencies(controller_context):
    (
        controller,
        verifier,
        account,
        _,
        thread,
        worker,
        thread_factory,
        worker_factory,
    ) = controller_context

    controller.start(account)

    thread_factory.assert_called_once_with()
    worker_factory.assert_called_once_with(verifier, account)

    worker.moveToThread.assert_called_once_with(thread)
    thread.start.assert_called_once_with()

    assert controller._thread is thread
    assert controller._worker is worker
    assert controller.is_running


def test_start_preserves_signal_wiring(controller_context):
    controller, _, account, _, thread, worker, *_ = (
        controller_context
    )

    controller.start(account)

    thread.started.connect.assert_called_once_with(worker.run)

    assert worker.finished.connect.call_args_list == [
        call(controller.result_ready.emit),
        call(thread.quit),
    ]

    assert worker.failed.connect.call_args_list == [
        call(controller.error_occurred.emit),
        call(thread.quit),
    ]

    assert thread.finished.connect.call_args_list == [
        call(worker.deleteLater),
        call(controller._on_thread_finished),
    ]


def test_start_preserves_lifecycle_order(controller_context):
    controller, _, account, _, thread, worker, *_ = (
        controller_context
    )

    timeline = Mock()
    timeline.attach_mock(thread, "thread")
    timeline.attach_mock(worker, "worker")

    def verify_start_state():
        assert controller._thread is thread
        assert controller._worker is worker
        assert controller.is_running

    thread.start.side_effect = verify_start_state

    controller.start(account)

    assert timeline.mock_calls == [
        call.worker.moveToThread(thread),
        call.thread.started.connect(worker.run),
        call.worker.finished.connect(controller.result_ready.emit),
        call.worker.failed.connect(controller.error_occurred.emit),
        call.worker.finished.connect(thread.quit),
        call.worker.failed.connect(thread.quit),
        call.thread.finished.connect(worker.deleteLater),
        call.thread.finished.connect(controller._on_thread_finished),
        call.thread.start(),
    ]


def test_duplicate_start_does_not_replace_active_operation(
    controller_context,
):
    (
        controller,
        _,
        account,
        _,
        thread,
        worker,
        thread_factory,
        worker_factory,
    ) = controller_context

    controller.start(account)
    controller.start(Mock())

    thread_factory.assert_called_once_with()

    assert worker_factory.call_count == 1
    assert thread.start.call_count == 1

    assert controller._thread is thread
    assert controller._worker is worker


def test_idle_shutdown_is_noop(controller_context):
    controller, _, _, _, thread, worker, *_ = controller_context

    finished = QSignalSpy(controller.finished)

    controller.shutdown()

    assert not controller.is_running
    assert finished.count() == 0
    assert not thread.mock_calls
    assert not worker.mock_calls


def test_active_shutdown_preserves_quit_wait_order(
    controller_context,
):
    controller, _, account, _, thread, worker, *_ = (
        controller_context
    )

    controller.start(account)

    thread.reset_mock()
    finished = QSignalSpy(controller.finished)

    controller.shutdown()

    assert thread.mock_calls == [
        call.quit(),
        call.wait(),
    ]

    assert controller._thread is thread
    assert controller._worker is worker
    assert controller.is_running
    assert finished.count() == 0


def test_completion_clears_state_before_notification(
    controller_context,
):
    controller, _, account, _, thread, _, *_ = controller_context

    controller.start(account)

    thread.reset_mock()

    finished = QSignalSpy(controller.finished)
    observed = []

    controller.finished.connect(
        lambda: observed.append((
            controller.is_running,
            controller._thread,
            controller._worker,
        ))
    )

    controller._on_thread_finished()

    assert thread.mock_calls == [
        call.wait(),
        call.deleteLater(),
    ]

    assert observed == [(False, None, None)]
    assert finished.count() == 1
    assert not controller.is_running


def test_duplicate_completion_is_noop(controller_context):
    controller, _, account, _, thread, _, *_ = controller_context

    controller.start(account)

    finished = QSignalSpy(controller.finished)

    controller._on_thread_finished()
    controller._on_thread_finished()

    assert finished.count() == 1
    thread.wait.assert_called_once_with()
    thread.deleteLater.assert_called_once_with()


def test_shutdown_then_completion_preserves_cleanup(
    controller_context,
):
    controller, _, account, _, thread, _, *_ = controller_context

    controller.start(account)

    thread.reset_mock()
    finished = QSignalSpy(controller.finished)

    controller.shutdown()
    controller._on_thread_finished()

    assert thread.mock_calls == [
        call.quit(),
        call.wait(),
        call.wait(),
        call.deleteLater(),
    ]

    assert not controller.is_running
    assert controller._worker is None
    assert finished.count() == 1


def test_restart_after_completion(controller_context):
    (
        controller,
        verifier,
        account,
        _,
        _,
        _,
        thread_factory,
        worker_factory,
    ) = controller_context

    controller.start(account)
    controller._on_thread_finished()

    next_thread = Mock()
    next_worker = Mock()
    next_account = Mock()

    thread_factory.return_value = next_thread
    worker_factory.return_value = next_worker

    controller.start(next_account)

    assert thread_factory.call_count == 2

    assert worker_factory.call_args_list == [
        call(verifier, account),
        call(verifier, next_account),
    ]

    assert controller._thread is next_thread
    assert controller._worker is next_worker

    next_thread.start.assert_called_once_with()


@pytest.mark.parametrize("fails", [False, True])
@pytest.mark.parametrize("key,provider", PROVIDERS)
def test_real_thread_outcome_and_cleanup(
    key,
    provider,
    fails,
    qtbot,
):
    module = import_module(
        f"socialflow.modules.accounts.controllers."
        f"{key}_verification_controller"
    )

    controller_class = getattr(
        module,
        provider + "VerificationController",
    )

    verifier = Mock()
    account = Mock()
    result = object()

    observed_threads = []

    def verify(received_account):
        observed_threads.append(QThread.currentThread())

        assert received_account is account

        if fails:
            raise RuntimeError("private-test-marker")

        return result

    verifier.verify.side_effect = verify

    controller = controller_class(verifier)

    ready = QSignalSpy(controller.result_ready)
    failed = QSignalSpy(controller.error_occurred)
    finished = QSignalSpy(controller.finished)

    main_thread = QThread.currentThread()

    try:
        with qtbot.waitSignal(controller.finished, timeout=5000):
            controller.start(account)

        verifier.verify.assert_called_once_with(account)

        assert len(observed_threads) == 1
        assert observed_threads[0] is not main_thread

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None
        assert finished.count() == 1

        if fails:
            assert ready.count() == 0
            assert failed.count() == 1
            assert failed.at(0)[0] == (
                f"{provider} connection verification failed unexpectedly."
            )
        else:
            assert ready.count() == 1
            assert ready.at(0)[0] is result
            assert failed.count() == 0
    finally:
        controller.shutdown()
