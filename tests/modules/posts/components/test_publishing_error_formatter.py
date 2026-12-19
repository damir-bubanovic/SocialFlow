import pytest

from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.components.publishing_error_formatter import (
    PublishingErrorFormatter,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)


@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (
            ConnectionError("Connection lost."),
            "Connection problem. Check your connection before retrying.",
        ),
        (
            TimeoutError("Request timed out."),
            "Connection problem. Check your connection before retrying.",
        ),
        (
            PublisherNotConfiguredError("Missing publisher."),
            "Publishing configuration needs attention.",
        ),
        (
            RuntimeError("Internal diagnostic information."),
            "Publishing failed. Please check the details.",
        ),
        (
            FacebookPageAccessError("Sensitive diagnostic"),
            "Facebook Page credentials could not be verified. "
            "Reconnect the Facebook Page in Accounts.",
        ),
    ],
)
def test_formats_publishing_errors(
    error: Exception,
    expected_message: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=error,
    )

    assert PublishingErrorFormatter.format(result) == expected_message

@pytest.mark.parametrize(
    ("code", "expected_message"),
    [
        (
            190,
            "Facebook access token expired or invalid. "
            "Reconnect the Facebook Page.",
        ),
        (
            200,
            "Facebook Page permissions are insufficient. "
            "Check the Page access permissions.",
        ),
        (
            10,
            "Facebook Page permissions are insufficient. "
            "Check the Page access permissions.",
        ),
        (
            100,
            "Publishing configuration needs attention.",
        ),
    ],
)
def test_formats_facebook_api_errors(
    code: int,
    expected_message: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    error = FacebookApiError(
        message="Sensitive API diagnostic: secret-token-123",
        status_code=400,
        code=code,
        is_transient=False,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=error,
    )

    formatted = PublishingErrorFormatter.format(result)

    assert formatted == expected_message
    assert "secret-token-123" not in formatted

@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
        PublishingDestination.WORDPRESS,
    ],
)
def test_formats_uncertain_publication_outcome(
    destination: PublishingDestination,
) -> None:
    account = Account(
        name="Publishing account",
        destination=destination,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=PublicationOutcomeUnknownError(
            "Sensitive diagnostic: secret-token-123"
        ),
    )

    assert PublishingErrorFormatter.credential_message(result) is None

    formatted = PublishingErrorFormatter.format(result)

    assert formatted == (
        "Publication could not be confirmed. "
        "Check the destination account before publishing again "
        "to avoid duplicate posts."
    )
    assert "secret-token-123" not in formatted

@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (
            InstagramAccountAccessError("secret-token-123"),
            "Instagram account credentials could not be verified. "
            "Reconnect the Instagram account in Accounts.",
        ),
        (
            InstagramApiError(
                message="secret-token-123",
                code=190,
            ),
            "Instagram access token expired or invalid. "
            "Reconnect the Instagram account.",
        ),
        (
            InstagramApiError(
                message="secret-token-123",
                code=10,
            ),
            "Instagram account permissions are insufficient. "
            "Check the Instagram publishing permissions.",
        ),
        (
            InstagramApiError(
                message="secret-token-123",
                code=200,
            ),
            "Instagram account permissions are insufficient. "
            "Check the Instagram publishing permissions.",
        ),
        (
            FacebookApiError(
                message="secret-token-123",
                code=190,
            ),
            "Facebook access token expired or invalid. "
            "Reconnect the Facebook Page.",
        ),
    ],
)
def test_formats_instagram_publication_credential_errors(
    error: Exception,
    expected_message: str,
) -> None:
    account = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=error,
    )

    guidance = PublishingErrorFormatter.credential_message(result)
    formatted = PublishingErrorFormatter.format(result)

    assert guidance == expected_message
    assert formatted == expected_message
    assert "secret-token-123" not in formatted

@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (
            InstagramApiError(
                message="secret-token-123",
                code=100,
            ),
            "Publishing configuration needs attention.",
        ),
        (
            InstagramApiError(
                message="secret-token-123",
                is_transient=True,
            ),
            "Connection problem. Check your connection before retrying.",
        ),
    ],
)
def test_formats_non_credential_instagram_api_errors(
    error: InstagramApiError,
    expected_message: str,
) -> None:
    account = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=error,
    )

    assert PublishingErrorFormatter.credential_message(result) is None

    formatted = PublishingErrorFormatter.format(result)

    assert formatted == expected_message
    assert "secret-token-123" not in formatted