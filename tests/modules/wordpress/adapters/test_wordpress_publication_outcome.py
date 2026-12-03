from email.message import Message
from http.client import IncompleteRead, RemoteDisconnected
from io import BytesIO
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.wordpress.adapters.wordpress_publisher import (
    WordPressPublisher,
)
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import (
    UrllibWordPressPostClient,
)


OPENER_PATH = (
    "socialflow.modules.wordpress.api."
    "urllib_wordpress_post_client.build_opener"
)

ENDPOINT = "https://example.com/wp-json/wp/v2/posts"


def make_publisher() -> WordPressPublisher:
    config = Mock()
    config.is_complete.return_value = True
    config.normalized.return_value = SimpleNamespace(
        site_url="https://example.com",
        username="admin",
    )

    account = SimpleNamespace(
        id="test-wordpress-account",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=config,
    )

    credentials = Mock()
    credentials.get.return_value = "secret-application-password"

    return WordPressPublisher(
        account=cast(Account, account),
        credential_store=credentials,
        post_client=UrllibWordPressPostClient(),
    )


def make_post() -> PreparedPost:
    return PreparedPost(
        source=Post(
            text="Hello WordPress",
            language=Language.ENGLISH,
            title="WordPress Test Title",
        ),
    )


def make_response(status: int) -> Mock:
    response = Mock()
    response.status = status
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)

    return response


def assert_single_publication_attempt(opener: Mock) -> None:
    opener.open.assert_called_once()

    request = opener.open.call_args.args[0]

    assert request.full_url == ENDPOINT
    assert request.get_method() == "POST"
    assert "secret-application-password" not in request.full_url
    assert b"secret-application-password" not in request.data


def test_successful_publication() -> None:
    publisher = make_publisher()

    with patch(OPENER_PATH) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = make_response(201)

        publisher.publish(make_post())

        assert_single_publication_attempt(opener)


@pytest.mark.parametrize(
    "status_code",
    [100, 200, 202, 204, 301, 302, 307, 308],
)
def test_unexpected_publication_response(
    status_code: int,
) -> None:
    publisher = make_publisher()

    with patch(OPENER_PATH) as build_opener:
        opener = build_opener.return_value
        opener.open.return_value = make_response(status_code)

        with pytest.raises(PublicationOutcomeUnknownError):
            publisher.publish(make_post())

        assert_single_publication_attempt(opener)


@pytest.mark.parametrize(
    "status_code",
    [408, 500, 502, 503, 504, 599],
)
def test_uncertain_http_error(
    status_code: int,
) -> None:
    publisher = make_publisher()

    error = HTTPError(
        url=ENDPOINT,
        code=status_code,
        msg="secret-application-password",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(OPENER_PATH) as build_opener:
        opener = build_opener.return_value
        opener.open.side_effect = error

        with pytest.raises(PublicationOutcomeUnknownError) as caught:
            publisher.publish(make_post())

        assert "secret-application-password" not in str(caught.value)

        assert_single_publication_attempt(opener)


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 409, 422, 429],
)
def test_confirmed_http_rejection(
    status_code: int,
) -> None:
    publisher = make_publisher()

    error = HTTPError(
        url=ENDPOINT,
        code=status_code,
        msg="secret-application-password",
        hdrs=Message(),
        fp=BytesIO(b""),
    )

    with patch(OPENER_PATH) as build_opener:
        opener = build_opener.return_value
        opener.open.side_effect = error

        with pytest.raises(
            RuntimeError,
            match=f"HTTP {status_code}",
        ) as caught:
            publisher.publish(make_post())

        assert "secret-application-password" not in str(caught.value)

        assert_single_publication_attempt(opener)


@pytest.mark.parametrize(
    "network_error",
    [
        TimeoutError("secret-application-password"),
        ConnectionResetError("secret-application-password"),
        RemoteDisconnected("secret-application-password"),
        IncompleteRead(b"secret-application-password"),
        URLError("secret-application-password"),
    ],
)
def test_uncertain_network_outcome(
    network_error: Exception,
) -> None:
    publisher = make_publisher()

    with patch(OPENER_PATH) as build_opener:
        opener = build_opener.return_value
        opener.open.side_effect = network_error

        with pytest.raises(PublicationOutcomeUnknownError) as caught:
            publisher.publish(make_post())

        assert "secret-application-password" not in str(caught.value)

        assert_single_publication_attempt(opener)
