from socialflow.modules.posts.services.error_classifier import ErrorCategory
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)


def test_publish_result_represents_success() -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=True,
    )

    assert result.account is account
    assert result.succeeded
    assert result.error is None


def test_publish_result_represents_failure() -> None:
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    error = RuntimeError("Publishing failed.")

    result = PublishResult(
        account=account,
        succeeded=False,
        error=error,
    )

    assert result.account is account
    assert not result.succeeded
    assert result.error is error


def test_successful_result_has_no_error_category() -> None:
    """Successful publishing must not have an error category."""
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=True,
    )

    assert result.error_category is None


def test_connection_failure_has_transient_category() -> None:
    """Connection failures must be classified as transient."""
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=ConnectionError("Connection lost."),
    )

    assert result.error_category is ErrorCategory.TRANSIENT


def test_unexpected_failure_has_unknown_category() -> None:
    """Unexpected exceptions must have an unknown classification."""
    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=RuntimeError("Unexpected failure."),
    )

    assert result.error_category is ErrorCategory.UNKNOWN

def test_uncertain_publication_result_is_not_retryable() -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=PublicationOutcomeUnknownError(
            "Remote publication could not be confirmed."
        ),
    )

    assert result.error_category is ErrorCategory.OUTCOME_UNKNOWN
    assert result.outcome_unknown
    assert not result.retry_eligible


def test_regular_failure_remains_retryable() -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=RuntimeError("Publishing failed."),
    )

    assert not result.outcome_unknown
    assert result.retry_eligible


def test_successful_publication_is_not_retryable() -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=True,
    )

    assert not result.outcome_unknown
    assert not result.retry_eligible
