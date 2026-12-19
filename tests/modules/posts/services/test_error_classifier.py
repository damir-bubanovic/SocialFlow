import pytest

from socialflow.modules.posts.services.error_classifier import (
    ErrorCategory,
    ErrorClassifier,
)
from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
    PublisherNotConfiguredError,
    PublishingError,
    PublicationOutcomeUnknownError,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)


@pytest.mark.parametrize(
    "error",
    [
        ConnectionError("Connection lost."),
        TimeoutError("Request timed out."),
    ],
)
def test_classifies_transient_errors(error: Exception) -> None:
    assert ErrorClassifier.classify(error) is ErrorCategory.TRANSIENT


@pytest.mark.parametrize(
    "error",
    [
        FacebookPageAccessError("Page identity mismatch"),
        InstagramAccountAccessError("Instagram identity mismatch"),
        InstagramAccountAccessError("Instagram access token is missing."),
        EmptyPostError("Post is empty."),
        PublisherNotConfiguredError("Publisher missing."),
        ImagePreparationNotConfiguredError("Image preparation missing."),
    ],
)
def test_classifies_permanent_errors(error: Exception) -> None:
    assert ErrorClassifier.classify(error) is ErrorCategory.PERMANENT


@pytest.mark.parametrize(
    "error",
    [
        PublishingError("Unexpected platform error."),
        ValueError("Unexpected value."),
        RuntimeError("Unexpected runtime failure."),
    ],
)
def test_classifies_unknown_errors(error: Exception) -> None:
    assert ErrorClassifier.classify(error) is ErrorCategory.UNKNOWN


def test_classifies_transient_facebook_api_error() -> None:
    error = FacebookApiError(
        message="Facebook service temporarily unavailable.",
        status_code=503,
        is_transient=True,
    )

    assert ErrorClassifier.classify(error) is ErrorCategory.TRANSIENT


def test_classifies_permanent_facebook_api_error() -> None:
    error = FacebookApiError(
        message="Facebook access token rejected.",
        status_code=400,
        code=190,
        is_transient=False,
    )

    assert ErrorClassifier.classify(error) is ErrorCategory.PERMANENT

def test_classifies_uncertain_publication_outcome() -> None:
    error = PublicationOutcomeUnknownError(
        "Remote publication could not be confirmed."
    )

    assert (
        ErrorClassifier.classify(error)
        is ErrorCategory.OUTCOME_UNKNOWN
    )

@pytest.mark.parametrize(
    ("is_transient", "expected_category"),
    [
        (True, ErrorCategory.TRANSIENT),
        (False, ErrorCategory.PERMANENT),
    ],
)
def test_classifies_instagram_api_error(
    is_transient: bool,
    expected_category: ErrorCategory,
) -> None:
    error = InstagramApiError(
        message="Instagram API request failed.",
        status_code=503 if is_transient else 400,
        is_transient=is_transient,
    )

    assert ErrorClassifier.classify(error) is expected_category
