import pytest

from socialflow.core.graph_api_error import GraphApiError
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.posts.services.error_classifier import ErrorCategory
from socialflow.modules.posts.services.error_classifier import ErrorClassifier
from socialflow.modules.posts.services.errors import PublicationOutcomeUnknownError


class CustomGraphApiError(GraphApiError):
    """An additional Graph API exception implementation."""


@pytest.mark.parametrize(
    "error_type",
    [
        GraphApiError,
        FacebookApiError,
        InstagramApiError,
        CustomGraphApiError,
    ],
)
@pytest.mark.parametrize(
    "is_transient, expected",
    [
        (True, ErrorCategory.TRANSIENT),
        (False, ErrorCategory.PERMANENT),
    ],
)
def test_classifies_graph_errors_polymorphically(
    error_type,
    is_transient,
    expected,
):
    error = error_type(
        message="Private diagnostic",
        status_code=503,
        code=2,
        is_transient=is_transient,
    )

    assert ErrorClassifier.classify(error) is expected


def test_outcome_unknown_retains_priority():
    error = PublicationOutcomeUnknownError(
        "Publication could not be confirmed."
    )

    assert ErrorClassifier.classify(error) is (
        ErrorCategory.OUTCOME_UNKNOWN
    )


@pytest.mark.parametrize(
    "error",
    [
        ConnectionError("Connection failed"),
        TimeoutError("Request timed out"),
    ],
)
def test_network_errors_remain_transient(error):
    assert ErrorClassifier.classify(error) is (
        ErrorCategory.TRANSIENT
    )


def test_unrelated_exception_remains_unknown():
    assert ErrorClassifier.classify(
        RuntimeError("Unexpected failure")
    ) is ErrorCategory.UNKNOWN


def test_structurally_similar_exception_is_not_graph_error():
    class UnrelatedError(Exception):
        is_transient = True
        status_code = 503
        code = 2

    assert ErrorClassifier.classify(
        UnrelatedError("Unrelated failure")
    ) is ErrorCategory.UNKNOWN
