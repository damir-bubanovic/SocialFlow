"""Tests for creating a Facebook Page post from uploaded photos."""

import json
from http.client import IncompleteRead, RemoteDisconnected
from typing import Any, Mapping, NoReturn
from urllib.parse import parse_qs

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


class RecordingAlbumTransport(FacebookHttpTransport):
    def __init__(
            self,
            response_body: bytes = b'{"id":"123_456"}',
            status_code: int = 200,
    ) -> None:
        self.response_body = response_body
        self.status_code = status_code
        self.requests: list[
            tuple[str, dict[str, str], bytes, float]
        ] = []

    def get(
        self,
        url: str,
        headers: Mapping[str, str],
        timeout: float,
    ) -> FacebookHttpResponse:
        raise AssertionError("Unexpected GET request.")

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


def make_service(
    transport: RecordingAlbumTransport,
) -> FacebookPublishingService:
    return FacebookPublishingService(
        FacebookGraphClient(
            "v24.0",
            transport=transport,
        )
    )


def test_creates_one_feed_post_with_multiple_photos() -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    post_id = service.publish_photo_album(
        page_id="123",
        access_token="secret-token",
        message="Holiday photos",
        photo_ids=("111", "222", "333"),
    )

    assert post_id == "123_456"
    assert len(transport.requests) == 1

    url, headers, body, _timeout = transport.requests[0]

    assert url == "https://graph.facebook.com/v24.0/123/feed"
    assert headers["Authorization"] == "Bearer secret-token"
    assert headers["Content-Type"] == (
        "application/x-www-form-urlencoded"
    )

    fields = parse_qs(body.decode("utf-8"))

    assert fields["message"] == ["Holiday photos"]

    for index, photo_id in enumerate(("111", "222", "333")):
        assert json.loads(
            fields[f"attached_media[{index}]"][0]
        ) == {"media_fbid": photo_id}

    assert "secret-token" not in url
    assert b"secret-token" not in body


def test_allows_empty_message_with_photos() -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    result = service.publish_photo_album(
        page_id="123",
        access_token="token",
        message="",
        photo_ids=("111", "222"),
    )

    assert result == "123_456"
    assert len(transport.requests) == 1


@pytest.mark.parametrize(
    "photo_ids",
    [
        (),
        ("111",),
        ("111", "111"),
        ("111", ""),
        ("111", "abc"),
        ("111", " 222"),
        ("111", "222/333"),
    ],
)
def test_rejects_invalid_photo_ids(
    photo_ids: tuple[str, ...],
) -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    with pytest.raises(ValueError):
        service.publish_photo_album(
            page_id="123",
            access_token="token",
            message="Photos",
            photo_ids=photo_ids,
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "invalid_ids",
    [
        None,
        ["111", "222"],
        ("111", 222),
    ],
)
def test_rejects_invalid_photo_id_types(
    invalid_ids: Any,
) -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    with pytest.raises(ValueError):
        service.publish_photo_album(
            page_id="123",
            access_token="token",
            message="Photos",
            photo_ids=invalid_ids,
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "page_id",
    ["", "abc", "123/456", None],
)
def test_rejects_invalid_page_id(
    page_id: Any,
) -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    with pytest.raises(ValueError, match="Page ID"):
        service.publish_photo_album(
            page_id=page_id,
            access_token="token",
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert transport.requests == []


@pytest.mark.parametrize(
    "token",
    ["", "   ", None],
)
def test_rejects_invalid_token(
    token: Any,
) -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    with pytest.raises(ValueError, match="access token"):
        service.publish_photo_album(
            page_id="123",
            access_token=token,
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert transport.requests == []


def test_rejects_invalid_message() -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    with pytest.raises(ValueError, match="message"):
        service.publish_photo_album(
            page_id="123",
            access_token="token",
            message=None,  # type: ignore[arg-type]
            photo_ids=("111", "222"),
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
def test_rejects_invalid_post_id(
    response_body: bytes,
) -> None:
    transport = RecordingAlbumTransport(response_body)
    service = make_service(transport)

    with pytest.raises(
            PublicationOutcomeUnknownError,
            match="post ID",
    ):
        service.publish_photo_album(
            page_id="123",
            access_token="token",
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert len(transport.requests) == 1

def test_accepts_ten_photo_ids() -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    photo_ids = tuple(str(index) for index in range(1, 11))

    result = service.publish_photo_album(
        page_id="123",
        access_token="token",
        message="Photos",
        photo_ids=photo_ids,
    )

    assert result == "123_456"
    assert len(transport.requests) == 1

    _, _, body, _ = transport.requests[0]
    fields = parse_qs(body.decode("utf-8"))

    for index, photo_id in enumerate(photo_ids):
        assert json.loads(
            fields[f"attached_media[{index}]"][0]
        ) == {"media_fbid": photo_id}


def test_rejects_eleven_photo_ids_before_http() -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

    photo_ids = tuple(str(index) for index in range(1, 12))

    with pytest.raises(ValueError, match="at most 10"):
        service.publish_photo_album(
            page_id="123",
            access_token="token",
            message="Photos",
            photo_ids=photo_ids,
        )

    assert transport.requests == []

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
def test_album_reports_uncertain_api_outcome(
    status_code: int,
    response_body: bytes,
) -> None:
    transport = RecordingAlbumTransport(
        response_body=response_body,
        status_code=status_code,
    )
    service = make_service(transport)

    with pytest.raises(
        PublicationOutcomeUnknownError,
    ) as exc_info:
        service.publish_photo_album(
            page_id="123",
            access_token="secret-page-token",
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert "secret-page-token" not in str(exc_info.value)
    assert len(transport.requests) == 1

@pytest.mark.parametrize(
    ("status_code", "error_code"),
    [
        (400, 100),
        (401, 190),
        (403, 200),
        (429, 4),
    ],
)
def test_album_preserves_confirmed_api_rejection(
    status_code: int,
    error_code: int,
) -> None:
    transport = RecordingAlbumTransport(
        response_body=(
            f'{{"error":{{"code":{error_code}}}}}'
        ).encode("utf-8"),
        status_code=status_code,
    )
    service = make_service(transport)

    with pytest.raises(FacebookApiError) as exc_info:
        service.publish_photo_album(
            page_id="123",
            access_token="secret-page-token",
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert exc_info.value.status_code == status_code
    assert exc_info.value.code == error_code
    assert "secret-page-token" not in str(exc_info.value)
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
def test_album_reports_uncertain_network_outcome(
    monkeypatch: pytest.MonkeyPatch,
    network_error: Exception,
) -> None:
    transport = RecordingAlbumTransport()
    service = make_service(transport)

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
        service.publish_photo_album(
            page_id="123",
            access_token="secret-page-token",
            message="Photos",
            photo_ids=("111", "222"),
        )

    assert len(calls) == 1
