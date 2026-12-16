"""WordPress HTTP post client basic tests."""

from email.message import Message
import base64
import json
from io import BytesIO
from unittest.mock import (
    patch,
)
from urllib.error import HTTPError
import pytest
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)

from tests.modules.wordpress.api.urllib_wordpress_post_client_helpers import (
    make_response,
)


def test_creates_wordpress_post():
    response = make_response()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()
        status = client.create_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            content="Hello WordPress",
            title="WordPress Test Title",
        )

        assert status == 201

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts"
    )
    assert request.get_method() == "POST"

    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "title": "WordPress Test Title",
        "content": "Hello WordPress",
        "status": "publish",
    }

    expected_auth = base64.b64encode(
        b"admin:secret"
    ).decode("ascii")

    assert request.get_header("Authorization") == (
        f"Basic {expected_auth}"
    )


@pytest.mark.parametrize("title", ["", " ", "   \t\n"])
def test_create_post_rejects_missing_title(title):
    client = UrllibWordPressPostClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        with pytest.raises(
            ValueError,
            match="WordPress post title must be a non-empty string",
        ):
            client.create_post(
                site_url="https://example.com",
                username="admin",
                application_password="secret",
                content="Hello WordPress",
                title=title,
            )

        build_opener.return_value.open.assert_not_called()


def test_returns_http_error_status():
    error = HTTPError(
        url="https://example.com/wp-json/wp/v2/posts",
        code=401,
        msg="Unauthorized",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.side_effect = error

        client = UrllibWordPressPostClient()

        status = client.create_post(
            "https://example.com",
            "admin",
            "wrong-password",
            "Test",
            title="WordPress Test Title",
        )

    assert status == 401


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:password@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "not-a-url",
    ],
)
def test_rejects_invalid_urls(url):
    client = UrllibWordPressPostClient()

    with pytest.raises(ValueError, match="HTTPS"):
        client.create_post(
            url,
            "admin",
            "secret",
            "Test",
        )


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("nan"), float("inf"), float("-inf"), True, False, "10", None],
)
def test_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="timeout"):
        UrllibWordPressPostClient(timeout=timeout)


def test_preserves_unicode_content():
    response = make_response()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        client.create_post(
            "https://example.com",
            "admin",
            "secret",
            "Č, ć, ž, š, đ — Hrvatski tekst",
            title="Hrvatski naslov",
        )

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data.decode("utf-8"))

    assert payload["content"] == (
        "Č, ć, ž, š, đ — Hrvatski tekst"
    )
    assert payload["title"] == "Hrvatski naslov"


def test_uses_configured_timeout():
    response = make_response()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient(timeout=5.0)

        client.create_post(
            "https://example.com",
            "admin",
            "secret",
            "Test",
            title="WordPress Test Title",
        )

    assert opener.open.call_args.kwargs["timeout"] == 5.0


def test_lists_recent_wordpress_posts():
    response = make_response(status=200)
    response.read.return_value = json.dumps(
        [
            {
                "id": 42,
                "date": "2026-10-14T10:30:00",
                "content": {
                    "rendered": "<p>Hello WordPress</p>"
                },
                "status": "publish",
            }
        ]
    ).encode("utf-8")

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient()

        posts = client.list_recent_posts(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            limit=5,
        )

    assert posts == [
        {
            "id": 42,
            "date": "2026-10-14T10:30:00",
            "content": {
                "rendered": "<p>Hello WordPress</p>"
            },
            "status": "publish",
        }
    ]

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts"
        "?per_page=5&orderby=date&order=desc"
    )
    assert request.get_method() == "GET"
    assert opener.open.call_args.kwargs["timeout"] == 10.0


def test_updates_existing_wordpress_post():
    response = make_response(status=200)

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = response

        client = UrllibWordPressPostClient(timeout=5.0)

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Ažurirani sadržaj čćžšđ",
        )

    assert status == 200

    request = opener.open.call_args.args[0]

    assert request.full_url == (
        "https://example.com/wp-json/wp/v2/posts/123"
    )
    assert request.get_method() == "POST"

    payload = json.loads(request.data.decode("utf-8"))

    assert payload == {
        "content": "Ažurirani sadržaj čćžšđ",
    }
    assert "status" not in payload

    expected_auth = base64.b64encode(
        b"admin:secret"
    ).decode("ascii")

    assert request.get_header("Authorization") == (
        f"Basic {expected_auth}"
    )
    assert request.get_header("Content-type") == (
        "application/json; charset=utf-8"
    )

    assert opener.open.call_args.kwargs["timeout"] == 5.0


@pytest.mark.parametrize(
    "post_id",
    [0, -1, True, False, "123", None, 12.5],
)
def test_update_post_rejects_invalid_post_id(post_id):
    client = UrllibWordPressPostClient()

    with pytest.raises(ValueError, match="post ID"):
        client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=post_id,
            content="Updated content",
        )


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 500],
)
def test_update_post_returns_http_error_status(status_code):
    error = HTTPError(
        url="https://example.com/wp-json/wp/v2/posts/123",
        code=status_code,
        msg="Update failed",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        build_opener.return_value.open.side_effect = error

        client = UrllibWordPressPostClient()

        status = client.update_post(
            site_url="https://example.com",
            username="admin",
            application_password="secret",
            post_id=123,
            content="Updated content",
        )

    assert status == status_code


@pytest.mark.parametrize(
    "site_url",
    [
        "https://example.com:invalid",
        "https://example.com:0",
        "https://example.com:65536",
        "https://example.com/wp-json",
        "https://example.com/wp-json/wp/v2/posts",
        "https://example.com/path/../other",
        "https://example.com/path/%2e%2e/other",
        "https://example.com/path/./other",
    ],
)
def test_post_client_rejects_unsafe_base_urls(site_url: str) -> None:
    client = UrllibWordPressPostClient()

    with patch(
        "socialflow.modules.wordpress.api."
        "urllib_wordpress_post_client.build_opener"
    ) as build_opener:
        with pytest.raises(ValueError, match="HTTPS"):
            client.create_post(
                site_url,
                "admin",
                "secret",
                "Test",
                title="Test title",
            )

        build_opener.assert_not_called()
