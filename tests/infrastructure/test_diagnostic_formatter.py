"""Tests for secure application diagnostic formatting."""

from functools import partial

import pytest

from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)


@pytest.mark.parametrize(
    "error_type",
    [
        ValueError,
        RuntimeError,
        ConnectionError,
        TimeoutError,
        OSError,
        PermissionError,
    ],
)
def test_formats_exception_type_without_raw_message(error_type):
    error = error_type("Sensitive exception details")

    result = DiagnosticFormatter.format(error)

    assert result == f"exception={error_type.__name__}"
    assert "Sensitive exception details" not in result


@pytest.mark.parametrize(
    ("error_factory", "exception_name"),
    [
        (partial(FacebookApiError), "FacebookApiError"),
        (partial(InstagramApiError), "InstagramApiError"),
    ],
)
def test_formats_structured_api_error(
    error_factory,
    exception_name: str,
):
    error = error_factory(
        message="Sensitive API response",
        status_code=403,
        code=200,
        subcode=123,
        is_transient=False,
        error_type="Sensitive API error type",
    )

    result = DiagnosticFormatter.format(error)

    assert f"exception={exception_name}" in result
    assert "http_status=403" in result
    assert "api_code=200" in result
    assert "api_subcode=123" in result
    assert "transient=false" in result

    assert "Sensitive API response" not in result
    assert "Sensitive API error type" not in result


def test_formats_transient_api_failure():
    error = FacebookApiError(
        message="Sensitive connection details",
        status_code=503,
        is_transient=True,
    )

    result = DiagnosticFormatter.format(error)

    assert "http_status=503" in result
    assert "transient=true" in result
    assert "Sensitive connection details" not in result


def test_omits_unavailable_api_properties():
    error = InstagramApiError(
        message="Sensitive API response",
    )

    result = DiagnosticFormatter.format(error)

    assert result == (
        "exception=InstagramApiError | transient=false"
    )


def test_includes_source_filename_and_line_number():
    try:
        raise ValueError("Sensitive diagnostic details")
    except ValueError as error:
        result = DiagnosticFormatter.format(error)

    assert "exception=ValueError" in result
    assert "source=test_diagnostic_formatter.py:" in result
    assert "Sensitive diagnostic details" not in result
    assert __file__ not in result


def test_uses_innermost_exception_source():
    def failing_operation():
        raise RuntimeError("Confidential internal details")

    with pytest.raises(RuntimeError) as exc_info:
        failing_operation()

    error = exc_info.value

    traceback = error.__traceback__
    assert traceback is not None

    while traceback.tb_next is not None:
        traceback = traceback.tb_next

    expected_line = traceback.tb_lineno
    result = DiagnosticFormatter.format(error)

    assert (
        f"source=test_diagnostic_formatter.py:{expected_line}"
        in result
    )
    assert "Confidential internal details" not in result


def test_does_not_expose_credentials():
    error = FacebookApiError(
        message=(
            "access_token=secret-token "
            "password=secret-password "
            "https://private.example.com"
        ),
        code=190,
    )

    result = DiagnosticFormatter.format(error)

    assert "api_code=190" in result
    assert "secret-token" not in result
    assert "secret-password" not in result
    assert "private.example.com" not in result


def test_does_not_include_full_traceback():
    try:
        raise RuntimeError("Private internal details")
    except RuntimeError as error:
        result = DiagnosticFormatter.format(error)

    assert "Traceback" not in result
    assert "Private internal details" not in result
    assert "\n" not in result