import http.client
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from socialflow.core.https_opener_factory import (
    NoRedirectHandler,
)

from socialflow.modules.wordpress.api.urllib_wordpress_http_client import (
    UrllibWordPressHttpClient,
)


@pytest.mark.parametrize(
    "site_url",
    [
        "http://example.com",
        "ftp://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "not-a-url",
    ],
)
def test_http_client_rejects_invalid_site_urls(
    site_url: str,
) -> None:
    client = UrllibWordPressHttpClient()

    with pytest.raises(ValueError):
        client.get_authenticated_user(
            site_url=site_url,
            username="admin",
            application_password="test-password",
        )


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("nan"), float("inf"), float("-inf"), True, False, "10", None],
)
def test_http_client_rejects_invalid_timeout(timeout) -> None:
    with pytest.raises(ValueError, match="timeout"):
        UrllibWordPressHttpClient(timeout=timeout)


class FakeHttpResponse:
    """Simulate a successful HTTP response."""

    def __init__(self, status: int) -> None:
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


def test_http_client_accepts_successful_response() -> None:
    client = UrllibWordPressHttpClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_http_client.build_opener"
    ) as mocked_opener:
        mocked_opener.return_value.open.return_value = (
            FakeHttpResponse(200)
        )

        result = client.get_authenticated_user(
            site_url="https://example.com",
            username="admin",
            application_password="test-password",
        )

    assert result.status_code == 200


@pytest.mark.parametrize("status_code", [401, 403])
def test_http_client_returns_authentication_error_status(
    status_code: int,
) -> None:
    client = UrllibWordPressHttpClient()

    error = HTTPError(
        url="https://example.com/wp-json/wp/v2/users/me",
        code=status_code,
        msg="Authentication failed",
        hdrs=http.client.HTTPMessage(),
        fp=BytesIO(b""),
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_http_client.build_opener"
    ) as mocked_opener:
        mocked_opener.return_value.open.side_effect = error

        result = client.get_authenticated_user(
            site_url="https://example.com",
            username="admin",
            application_password="wrong-password",
        )

    assert result.status_code == status_code


def test_http_client_disables_redirects() -> None:
    client = UrllibWordPressHttpClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_http_client.build_opener"
    ) as mocked_opener:
        mocked_opener.return_value.open.return_value = (
            FakeHttpResponse(200)
        )

        client.get_authenticated_user(
            site_url="https://example.com",
            username="admin",
            application_password="test-password",
        )

        handlers = mocked_opener.call_args.args

    assert any(
        isinstance(handler, NoRedirectHandler)
        for handler in handlers
    )

@pytest.mark.parametrize(
    "site_url",
    [
        "https://example.com:invalid",
        "https://example.com:0",
        "https://example.com:65536",
        "https://example.com/wp-json",
        "https://example.com/wp-json/wp/v2/users",
        "https://example.com/path/../other",
        "https://example.com/path/%2e%2e/other",
        "https://example.com/path/./other",
    ],
)
def test_http_client_rejects_unsafe_base_urls(site_url: str) -> None:
    client = UrllibWordPressHttpClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_http_client.build_opener"
    ) as build_opener:
        with pytest.raises(ValueError, match="HTTPS"):
            client.get_authenticated_user(
                site_url=site_url,
                username="admin",
                application_password="test-password",
            )

        build_opener.assert_not_called()