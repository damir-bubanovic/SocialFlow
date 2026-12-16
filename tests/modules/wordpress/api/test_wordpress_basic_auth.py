import base64

import pytest

from socialflow.modules.wordpress.api.wordpress_basic_auth import (
    build_wordpress_basic_authorization,
)


@pytest.mark.parametrize(
    ("username", "password", "expected"),
    [
        ("user", "pass", "Basic dXNlcjpwYXNz"),
        ("admin", "secret", "Basic YWRtaW46c2VjcmV0"),
        ("", "", "Basic Og=="),
        ("user", "", "Basic dXNlcjo="),
        ("", "pass", "Basic OnBhc3M="),
    ],
)
def test_builds_expected_authorization_header(
    username,
    password,
    expected,
):
    assert build_wordpress_basic_authorization(
        username,
        password,
    ) == expected


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("željko", "lozinka"),
        ("用户", "密码"),
        ("δοκιμή", "κωδικός"),
        ("пользователь", "пароль"),
        ("user", "🔑"),
        ("é", "e\u0301"),
    ],
)
def test_preserves_unicode_credentials(
    username,
    password,
):
    authorization = build_wordpress_basic_authorization(
        username,
        password,
    )

    scheme, encoded = authorization.split(" ", 1)

    assert scheme == "Basic"
    assert encoded.isascii()

    assert base64.b64decode(
        encoded,
        validate=True,
    ) == f"{username}:{password}".encode("utf-8")


@pytest.mark.parametrize(
    ("username", "password"),
    [
        (" user", "pass"),
        ("user ", "pass"),
        ("user", " pass "),
        ("user", "abcd efgh ijkl mnop"),
        (" user ", " pass "),
        ("user", "pass\tword"),
    ],
)
def test_preserves_credential_whitespace(
    username,
    password,
):
    authorization = build_wordpress_basic_authorization(
        username,
        password,
    )

    decoded = base64.b64decode(
        authorization.removeprefix("Basic "),
        validate=True,
    ).decode("utf-8")

    assert decoded == f"{username}:{password}"


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("user@example.com", "p@ss!word"),
        ("user", "one:two:three"),
        ("user:name", "password"),
        ("user", 'quote"and\\slash'),
        ("user", "a+b/c=d"),
    ],
)
def test_preserves_special_characters(
    username,
    password,
):
    authorization = build_wordpress_basic_authorization(
        username,
        password,
    )

    decoded = base64.b64decode(
        authorization.removeprefix("Basic "),
        validate=True,
    ).decode("utf-8")

    assert decoded == f"{username}:{password}"


def test_encoding_is_deterministic():
    first = build_wordpress_basic_authorization(
        "user",
        "test-password",
    )

    second = build_wordpress_basic_authorization(
        "user",
        "test-password",
    )

    assert first == second


def test_credentials_are_not_reused_between_calls():
    first = build_wordpress_basic_authorization(
        "first-user",
        "first-password",
    )

    second = build_wordpress_basic_authorization(
        "second-user",
        "second-password",
    )

    assert first != second

    assert base64.b64decode(
        second.removeprefix("Basic "),
        validate=True,
    ) == b"second-user:second-password"


def test_long_credentials_do_not_wrap_header():
    username = "user" * 100
    password = "password" * 100

    authorization = build_wordpress_basic_authorization(
        username,
        password,
    )

    assert authorization.startswith("Basic ")
    assert "\r" not in authorization
    assert "\n" not in authorization

    assert base64.b64decode(
        authorization.removeprefix("Basic "),
        validate=True,
    ) == f"{username}:{password}".encode("utf-8")


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("\ud800", "password"),
        ("user", "\ud800"),
    ],
)
def test_invalid_unicode_encoding_error_propagates(
    username,
    password,
):
    with pytest.raises(UnicodeEncodeError):
        build_wordpress_basic_authorization(
            username,
            password,
        )
