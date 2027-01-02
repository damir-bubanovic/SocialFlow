"""Tests for safe publishing diagnostic descriptions."""

from functools import partial

import pytest

from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
    PublisherNotConfiguredError,
    PublicationOutcomeUnknownError,
)
from socialflow.modules.posts.services.publishing_diagnostic_formatter import (
    PublishingDiagnosticFormatter,
)


@pytest.mark.parametrize(
    ("error_type", "category", "description"),
    [
        (
            ConnectionError,
            "transient",
            "A publishing connection failed.",
        ),
        (
            TimeoutError,
            "transient",
            "The publishing operation timed out.",
        ),
        (
            EmptyPostError,
            "permanent",
            "The post is empty.",
        ),
        (
            PublisherNotConfiguredError,
            "permanent",
            "No publisher is configured for the destination.",
        ),
        (
            ImagePreparationNotConfiguredError,
            "permanent",
            "Image preparation is not configured.",
        ),
        (
            PermissionError,
            "unknown",
            "A required operation was denied.",
        ),
        (
            OSError,
            "unknown",
            "An operating system or input/output operation failed.",
        ),
        (
            ValueError,
            "unknown",
            "Publishing encountered an invalid value.",
        ),
        (
            RuntimeError,
            "unknown",
            "An unexpected publishing error occurred.",
        ),
    ],
)
def test_formats_safe_publishing_description(
    error_type,
    category,
    description,
):
    error = error_type("Sensitive exception details")

    result = PublishingDiagnosticFormatter.format(error)

    assert f"exception={error_type.__name__}" in result
    assert f"category={category}" in result
    assert f"reason={description}" in result
    assert "Sensitive exception details" not in result


@pytest.mark.parametrize(
    ("error_factory", "exception_name"),
    [
        (partial(FacebookApiError), "FacebookApiError"),
        (partial(InstagramApiError), "InstagramApiError"),
    ],
)
@pytest.mark.parametrize(
    ("code", "description"),
    [
        (190, "Access token expired or invalid."),
        (10, "Insufficient platform permissions."),
        (200, "Insufficient platform permissions."),
        (999, "Platform API request failed."),
    ],
)
def test_formats_api_error_description(
    error_factory,
    exception_name: str,
    code: int,
    description: str,
):
    error = error_factory(
        message="Sensitive API response",
        status_code=400,
        code=code,
    )

    result = PublishingDiagnosticFormatter.format(error)

    assert f"exception={exception_name}" in result
    assert "http_status=400" in result
    assert f"api_code={code}" in result
    assert "category=permanent" in result
    assert f"reason={description}" in result
    assert "Sensitive API response" not in result


@pytest.mark.parametrize(
    "error_factory",
    [
        partial(FacebookApiError),
        partial(InstagramApiError),
    ],
)
def test_formats_transient_api_failure(error_factory):
    error = error_factory(
        message="Confidential API details",
        status_code=503,
        is_transient=True,
    )

    result = PublishingDiagnosticFormatter.format(error)

    assert "category=transient" in result
    assert "transient=true" in result
    assert "reason=Temporary platform API failure." in result
    assert "Confidential API details" not in result


def test_formats_unknown_publication_outcome():
    error = PublicationOutcomeUnknownError(
        "Sensitive remote publication details"
    )

    result = PublishingDiagnosticFormatter.format(error)

    assert "category=outcome_unknown" in result
    assert "Remote publication could not be confirmed." in result
    assert "Check the destination before retrying." in result
    assert "Sensitive remote publication details" not in result


def test_does_not_expose_sensitive_information():
    error = ValueError(
        "access_token=secret-token "
        "password=secret-password "
        "account=private-account "
        "https://private.example.com"
    )

    result = PublishingDiagnosticFormatter.format(error)

    assert "exception=ValueError" in result
    assert "category=unknown" in result

    assert "secret-token" not in result
    assert "secret-password" not in result
    assert "private-account" not in result
    assert "private.example.com" not in result


def test_preserves_exception_source_location():
    try:
        raise RuntimeError("Sensitive internal details")
    except RuntimeError as error:
        result = PublishingDiagnosticFormatter.format(error)

    assert "source=test_publishing_diagnostic_formatter.py:" in result
    assert "category=unknown" in result
    assert "Sensitive internal details" not in result
    assert __file__ not in result