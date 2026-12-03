from contextlib import contextmanager
from typing import Iterator

import pytest

from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)


def test_instagram_api_error_preserves_structured_fields() -> None:
    error = InstagramApiError(
        message="API request failed.",
        status_code=429,
        code=4,
        subcode=123,
        is_transient=True,
        error_type="OAuthException",
    )

    assert error.status_code == 429
    assert error.code == 4
    assert error.subcode == 123
    assert error.is_transient is True
    assert error.error_type == "OAuthException"


def test_instagram_api_error_has_safe_string_representation() -> None:
    error = InstagramApiError(
        message="Sensitive token: secret-value",
        status_code=400,
        code=190,
        subcode=463,
        error_type="SensitiveErrorType",
    )

    result = str(error)

    assert "Instagram API request failed" in result
    assert "HTTP 400" in result
    assert "code 190" in result
    assert "subcode 463" in result

    assert "secret-value" not in result
    assert "SensitiveErrorType" not in result


def test_instagram_api_error_trims_message() -> None:
    error = InstagramApiError(
        message="  Request failed.  ",
    )

    assert error.message == "Request failed."


@pytest.mark.parametrize(
    "message",
    ["", "   ", None, 123],
)
def test_instagram_api_error_rejects_invalid_message(
    message: object,
) -> None:
    with pytest.raises(ValueError):
        InstagramApiError(message=message)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "field_name",
    ["status_code", "code", "subcode"],
)
def test_instagram_api_error_rejects_invalid_integer_fields(
    field_name: str,
) -> None:
    with pytest.raises(ValueError):
        InstagramApiError(
            message="Request failed.",
            **{field_name: True},
        )


def test_instagram_api_error_rejects_invalid_transient_flag() -> None:
    with pytest.raises(ValueError):
        InstagramApiError(
            message="Request failed.",
            is_transient="yes",  # type: ignore[arg-type]
        )


def test_instagram_api_error_rejects_invalid_error_type() -> None:
    with pytest.raises(ValueError):
        InstagramApiError(
            message="Request failed.",
            error_type=123,  # type: ignore[arg-type]
        )


def test_instagram_api_error_is_an_exception() -> None:
    error = InstagramApiError(
        message="Request failed.",
    )

    assert isinstance(error, Exception)


def test_instagram_api_error_does_not_expose_message_in_repr() -> None:
    error = InstagramApiError(
        message="secret-value",
    )

    assert "secret-value" not in repr(error)



@contextmanager
def exception_passthrough() -> Iterator[None]:
    yield


def test_instagram_api_error_propagates_through_context_manager() -> None:
    error = InstagramApiError(
        message="Sensitive diagnostic detail",
        status_code=503,
        code=2,
        is_transient=True,
    )

    with pytest.raises(InstagramApiError) as caught:
        with exception_passthrough():
            raise error

    assert caught.value is error
    assert caught.value.status_code == 503
    assert caught.value.code == 2
    assert caught.value.is_transient is True
    assert "Sensitive diagnostic detail" not in str(caught.value)


def test_instagram_api_error_supports_traceback_assignment() -> None:
    error = InstagramApiError(message="Request failed")

    with pytest.raises(InstagramApiError):
        raise error

    assert error.__traceback__ is not None

    error.__traceback__ = None

    assert error.__traceback__ is None


def test_instagram_api_error_supports_exception_chaining() -> None:
    error = InstagramApiError(message="Request failed")
    cause = RuntimeError("Underlying failure")

    error.__cause__ = cause
    error.__context__ = cause
    error.__suppress_context__ = True

    assert error.__cause__ is cause
    assert error.__context__ is cause
    assert error.__suppress_context__ is True


def test_instagram_api_error_supports_exception_notes() -> None:
    error = InstagramApiError(message="Request failed")

    error.add_note("Publication diagnostic")

    assert error.__notes__ == ["Publication diagnostic"]
