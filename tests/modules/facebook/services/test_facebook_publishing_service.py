from http.client import IncompleteRead, RemoteDisconnected
from typing import Mapping, NoReturn

import pytest

from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.api.facebook_http_transport import (
    FacebookHttpResponse,
    FacebookHttpTransport,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)


class RecordingPublishingTransport(FacebookHttpTransport):
    def __init__(self) -> None:
        self.requests: list[
            tuple[str, dict[str, str], bytes, float]
        ] = []
        self.response_body = b'{"id":"123_456"}'
        self.status_code = 200

    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FacebookHttpResponse:
        raise NotImplementedError("GET is not supported.")

    def post(
        self,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout: float,
    ) -> FacebookHttpResponse:
        self.requests.append(
            (url, dict(headers), body, timeout)
        )

        return FacebookHttpResponse(
            status_code=self.status_code,
            body=self.response_body,
        )


def test_publish_text_returns_facebook_post_id() -> None:
    transport = RecordingPublishingTransport()
    client = FacebookGraphClient(
        "v24.0",
        transport=transport,
    )
    service = FacebookPublishingService(client)

    post_id = service.publish_text(
        page_id="123",
        access_token="page-secret-token",
        message="Hello Facebook!",
    )

    assert post_id == "123_456"
    assert len(transport.requests) == 1

    url, headers, body, _timeout = transport.requests[0]

    assert url == "https://graph.facebook.com/v24.0/123/feed"
    assert headers["Authorization"] == "Bearer page-secret-token"
    assert body == b"message=Hello+Facebook%21"
    assert "page-secret-token" not in url


@pytest.mark.parametrize(
    "page_id",
    [
        "",
        "   ",
        "abc",
        "123/456",
        "../123",
        "123?access_token=secret",
        None,
        123,
    ],
)
def test_publish_text_rejects_invalid_page_id(page_id) -> None:
    transport = RecordingPublishingTransport()
    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(ValueError, match="Page ID"):
        service.publish_text(
            page_id=page_id,
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "access_token",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_publish_text_rejects_invalid_access_token(
    access_token,
) -> None:
    transport = RecordingPublishingTransport()
    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(ValueError, match="access token"):
        service.publish_text(
            page_id="123",
            access_token=access_token,
            message="Hello Facebook!",
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "message",
    [
        "",
        "   ",
        "\n\t",
        None,
        123,
    ],
)
def test_publish_text_rejects_invalid_message(message) -> None:
    transport = RecordingPublishingTransport()
    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(ValueError, match="message"):
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message=message,
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "response_body",
    [
        b"{}",
        b'{"id":null}',
        b'{"id":123}',
        b'{"id":""}',
        b'{"id":"   "}',
    ],
)
def test_publish_text_rejects_invalid_post_id(
    response_body: bytes,
) -> None:
    transport = RecordingPublishingTransport()
    transport.response_body = response_body

    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(
            PublicationOutcomeUnknownError,
            match="post ID",
    ):
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    assert len(transport.requests) == 1


def test_publish_text_preserves_structured_graph_api_error() -> None:
    transport = RecordingPublishingTransport()
    transport.status_code = 403
    transport.response_body = (
        b'{"error":{"message":"page-secret-token",'
        b'"type":"OAuthException","code":200}}'
    )

    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(FacebookApiError) as exc_info:
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    error = exc_info.value

    assert error.status_code == 403
    assert error.code == 200
    assert error.error_type == "OAuthException"
    assert error.is_transient is False
    assert "page-secret-token" not in str(error)
    assert "page-secret-token" not in error.message
    assert len(transport.requests) == 1


@pytest.mark.parametrize(
    ("status_code", "response_body"),
    [
        (500, b'{"error":{"code":2}}'),
        (502, b"Bad Gateway"),
        (503, b'{"error":{"code":4}}'),
        (504, b"Gateway Timeout"),
        (408, b"Request Timeout"),
        (200, b"Invalid JSON"),
        (200, b"[]"),
        (201, b'{"id":"123_456"}'),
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
def test_publish_text_reports_uncertain_api_outcome(
    status_code: int,
    response_body: bytes,
) -> None:
    transport = RecordingPublishingTransport()
    transport.status_code = status_code
    transport.response_body = response_body

    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(
        PublicationOutcomeUnknownError,
    ) as exc_info:
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    assert "page-secret-token" not in str(exc_info.value)
    assert len(transport.requests) == 1

@pytest.mark.parametrize(
    ("status_code", "response_body", "expected_code"),
    [
        (400, b'{"error":{"code":100}}', 100),
        (401, b'{"error":{"code":190}}', 190),
        (403, b'{"error":{"code":200}}', 200),
        (429, b'{"error":{"code":4}}', 4),
    ],
)
def test_publish_text_preserves_confirmed_api_rejection(
    status_code: int,
    response_body: bytes,
    expected_code: int,
) -> None:
    transport = RecordingPublishingTransport()
    transport.status_code = status_code
    transport.response_body = response_body

    service = FacebookPublishingService(
        FacebookGraphClient("v24.0", transport=transport)
    )

    with pytest.raises(FacebookApiError) as exc_info:
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    assert exc_info.value.status_code == status_code
    assert exc_info.value.code == expected_code
    assert len(transport.requests) == 1

@pytest.mark.parametrize(
    "network_error",
    [
        TimeoutError("Request timed out"),
        ConnectionResetError("Connection reset"),
        RemoteDisconnected("Remote connection closed"),
        IncompleteRead(b'{"id":'),
    ],
)
def test_publish_text_reports_uncertain_network_outcome(
    network_error: Exception,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    transport = RecordingPublishingTransport()

    client = FacebookGraphClient(
        "v24.0",
        transport=transport,
    )

    service = FacebookPublishingService(client)

    calls: list[bool] = []

    def interrupted_request(
            **_kwargs,
    ) -> NoReturn:
        calls.append(True)
        raise network_error

    monkeypatch.setattr(
        transport,
        "post",
        interrupted_request,
    )

    with pytest.raises(PublicationOutcomeUnknownError):
        service.publish_text(
            page_id="123",
            access_token="page-secret-token",
            message="Hello Facebook!",
        )

    assert len(calls) == 1
