"""Regression tests for shared verification worker behavior."""

import logging
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QObject
from PySide6.QtTest import QSignalSpy

from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.workers.base_verification_worker import (
    BaseVerificationWorker,
)
from socialflow.modules.accounts.workers.facebook_verification_worker import (
    FacebookVerificationWorker,
)
from socialflow.modules.accounts.workers.instagram_verification_worker import (
    InstagramVerificationWorker,
)
from socialflow.modules.accounts.workers.wordpress_verification_worker import (
    WordPressVerificationWorker,
)


PROVIDERS = (
    (FacebookVerificationWorker, "Facebook"),
    (InstagramVerificationWorker, "Instagram"),
    (WordPressVerificationWorker, "WordPress"),
)

SECRET = "private-credential-test-marker"


@pytest.fixture(params=PROVIDERS, ids=[
    "facebook",
    "instagram",
    "wordpress",
])
def worker_context(request, qapp):
    worker_class, provider = request.param

    verifier = Mock()
    account = Mock()
    worker = worker_class(verifier, account)

    return (
        worker,
        provider,
        verifier,
        account,
        QSignalSpy(worker.finished),
        QSignalSpy(worker.failed),
    )


def test_provider_worker_inherits_shared_qobject(worker_context):
    worker, *_ = worker_context

    assert isinstance(worker, BaseVerificationWorker)
    assert isinstance(worker, QObject)
    assert type(worker).run is BaseVerificationWorker.run


def test_worker_preserves_injected_dependencies(worker_context):
    worker, _, verifier, account, *_ = worker_context

    assert worker._verifier is verifier
    assert worker._account is account


def test_success_emits_original_result_once(worker_context):
    worker, _, verifier, account, finished, failed = worker_context

    result = object()
    verifier.verify.return_value = result

    worker.run()

    verifier.verify.assert_called_once_with(account)

    assert finished.count() == 1
    assert finished.at(0)[0] is result
    assert failed.count() == 0


def test_credential_error_emits_safe_provider_message(
    worker_context,
    caplog,
):
    worker, provider, verifier, account, finished, failed = worker_context

    verifier.verify.side_effect = CredentialStorageError(SECRET)

    with caplog.at_level(logging.ERROR):
        worker.run()

    verifier.verify.assert_called_once_with(account)

    assert finished.count() == 0
    assert failed.count() == 1

    assert failed.at(0)[0] == (
        f"Could not access stored {provider} credentials."
    )

    assert SECRET not in failed.at(0)[0]
    assert SECRET not in caplog.text


@pytest.mark.parametrize("error_type", [
    RuntimeError,
    ValueError,
    TypeError,
    OSError,
])
def test_unexpected_error_emits_safe_failure(
    worker_context,
    error_type,
    caplog,
):
    worker, provider, verifier, account, finished, failed = worker_context

    verifier.verify.side_effect = error_type(SECRET)

    with caplog.at_level(logging.ERROR):
        worker.run()

    verifier.verify.assert_called_once_with(account)

    assert finished.count() == 0
    assert failed.count() == 1

    assert failed.at(0)[0] == (
        f"{provider} connection verification failed unexpectedly."
    )

    assert SECRET not in failed.at(0)[0]
    assert SECRET not in caplog.text

    records = [
        record
        for record in caplog.records
        if record.name == type(worker).__module__
    ]

    assert len(records) == 1

    assert records[0].getMessage() == (
        f"Unexpected {provider} verification failure: "
        f"{error_type.__name__}"
    )


@pytest.mark.parametrize("error_type", [
    LookupError,
    AssertionError,
    Exception,
])
def test_provider_specific_exception_boundary(
    worker_context,
    error_type,
):
    worker, provider, verifier, account, finished, failed = worker_context

    verifier.verify.side_effect = error_type(SECRET)

    if provider == "WordPress":
        worker.run()

        assert failed.count() == 1
        assert failed.at(0)[0] == (
            "WordPress connection verification failed unexpectedly."
        )
    else:
        with pytest.raises(error_type):
            worker.run()

        assert failed.count() == 0

    verifier.verify.assert_called_once_with(account)
    assert finished.count() == 0


@pytest.mark.parametrize("error_type", [
    KeyboardInterrupt,
    SystemExit,
])
def test_base_exceptions_are_not_swallowed(
    worker_context,
    error_type,
):
    worker, _, verifier, account, finished, failed = worker_context

    verifier.verify.side_effect = error_type()

    with pytest.raises(error_type):
        worker.run()

    verifier.verify.assert_called_once_with(account)

    assert finished.count() == 0
    assert failed.count() == 0


def test_worker_signals_are_instance_local(worker_context):
    worker, _, verifier, _, finished, failed = worker_context

    other = type(worker)(Mock(), Mock())

    other_finished = QSignalSpy(other.finished)
    other_failed = QSignalSpy(other.failed)

    verifier.verify.return_value = object()

    worker.run()

    assert finished.count() == 1
    assert failed.count() == 0
    assert other_finished.count() == 0
    assert other_failed.count() == 0


def test_provider_exception_policy_is_preserved(worker_context):
    worker, provider, *_ = worker_context

    expected = (
        (Exception,)
        if provider == "WordPress"
        else (RuntimeError, ValueError, TypeError, OSError)
    )

    assert worker._unexpected_errors == expected
