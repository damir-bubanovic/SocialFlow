from http.client import IncompleteRead, RemoteDisconnected
from typing import Mapping
from urllib.parse import parse_qs

import pytest

from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.api.instagram_http_transport import (
    InstagramHttpResponse,
    InstagramHttpTransport,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)


class RecordingPublicationTransport(InstagramHttpTransport):
    def __init__(
        self,
        status_code: int = 200,
        response_body: bytes = b'{"id":"987654321"}',
        network_error: Exception | None = None,
    ) -> None:
        self.response = InstagramHttpResponse(
            status_code=status_code,
            body=response_body,
        )
        self.network_error = network_error

        self.get_requests: list[
            tuple[str, dict[str, str], float]
        ] = []

        self.post_requests: list[
            tuple[str, dict[str, str], bytes, float]
        ] = []

    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> InstagramHttpResponse:
        self.get_requests.append(
            (url, dict(headers), timeout)
        )

        return InstagramHttpResponse(
            status_code=200,
            body=b'{"status_code":"FINISHED"}',
        )

    def post(
        self,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout: float,
    ) -> InstagramHttpResponse:
        self.post_requests.append(
            (url, dict(headers), body, timeout)
        )

        if self.network_error is not None:
            raise self.network_error

        return self.response


def make_service(
    transport: RecordingPublicationTransport,
) -> InstagramPublishingService:
    return InstagramPublishingService(
        InstagramGraphClient(
            "v24.0",
            transport=transport,
        )
    )


def publish_container(
    service: InstagramPublishingService,
) -> str:
    return service.publish_media_container(
        instagram_user_id="123456789",
        container_id="17890000000000001",
        access_token="secret-access-token",
    )


def assert_single_publication_attempt(
    transport: RecordingPublicationTransport,
) -> None:
    assert len(transport.get_requests) == 1
    assert len(transport.post_requests) == 1

    url, headers, body, _ = transport.post_requests[0]

    assert url == (
        "https://graph.instagram.com/v24.0/"
        "123456789/media_publish"
    )

    assert headers["Authorization"] == (
        "Bearer secret-access-token"
    )

    assert parse_qs(body.decode("utf-8")) == {
        "creation_id": ["17890000000000001"],
    }

    assert "secret-access-token" not in url
    assert b"secret-access-token" not in body


def test_successful_publication_returns_media_id() -> None:
    transport = RecordingPublicationTransport()
    service = make_service(transport)

    assert publish_container(service) == "987654321"

    assert_single_publication_attempt(transport)


@pytest.mark.parametrize(
    "status_code,response_body",
    [
        (500, b'{"error":{"code":2}}'),
        (502, b"Bad Gateway"),
        (503, b'{"error":{"code":4}}'),
        (504, b"Gateway Timeout"),
        (408, b"Request Timeout"),
        (200, b"Invalid JSON"),
        (200, b"[]"),
        (200, b"{}"),
        (200, b'{"id":null}'),
        (200, b'{"id":123}'),
        (200, b'{"id":"invalid"}'),
        (200, b'{"error":{"code":100}}'),
        (201, b'{"id":"987654321"}'),
        (400, b"Invalid JSON"),
        (401, b"Unauthorized"),
        (403, b"{}"),
        (429, b"[]"),
        (400, b'{"error":{}}'),
        (400, b'{"error":{"code":null}}'),
        (400, b'{"error":{"code":"100"}}'),
        (400, b'{"error":{"code":true}}'),
    ],
)
def test_uncertain_publication_response(
    status_code: int,
    response_body: bytes,
) -> None:
    transport = RecordingPublicationTransport(
        status_code=status_code,
        response_body=response_body,
    )
    service = make_service(transport)

    with pytest.raises(PublicationOutcomeUnknownError) as caught:
        publish_container(service)

    assert "secret-access-token" not in str(caught.value)

    assert_single_publication_attempt(transport)


@pytest.mark.parametrize(
    "status_code,error_code",
    [
        (400, 100),
        (401, 190),
        (403, 200),
        (429, 4),
    ],
)
def test_confirmed_publication_rejection(
    status_code: int,
    error_code: int,
) -> None:
    response_body = (
        f'{{"error":{{"code":{error_code},'
        f'"message":"secret-access-token"}}}}'
    ).encode("utf-8")

    transport = RecordingPublicationTransport(
        status_code=status_code,
        response_body=response_body,
    )
    service = make_service(transport)

    with pytest.raises(InstagramApiError) as caught:
        publish_container(service)

    assert caught.value.status_code == status_code
    assert caught.value.code == error_code
    assert "secret-access-token" not in str(caught.value)

    assert_single_publication_attempt(transport)


@pytest.mark.parametrize(
    "network_error",
    [
        TimeoutError("Request timed out"),
        ConnectionResetError("Connection reset"),
        RemoteDisconnected("Remote connection closed"),
        IncompleteRead(b'{"id":'),
    ],
)
def test_uncertain_publication_network_outcome(
    network_error: Exception,
) -> None:
    transport = RecordingPublicationTransport(
        network_error=network_error,
    )
    service = make_service(transport)

    with pytest.raises(PublicationOutcomeUnknownError):
        publish_container(service)

    assert_single_publication_attempt(transport)
