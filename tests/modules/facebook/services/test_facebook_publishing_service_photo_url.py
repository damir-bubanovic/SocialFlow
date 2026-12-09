"""Tests for retrieving Facebook-hosted photo URLs."""
from typing import cast
from unittest.mock import Mock

import pytest

from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)


def make_service(
    response: dict,
) -> tuple[FacebookPublishingService, Mock]:
    client = Mock(spec=FacebookGraphClient)
    client.get.return_value = response

    return FacebookPublishingService(client), client


def test_retrieves_photo_image_url() -> None:
    image_url = (
        "https://scontent.example.fbcdn.net/photo.jpg"
    )

    service, client = make_service(
        {
            "images": [
                {
                    "source": image_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    result = service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    )

    assert result == image_url

    client.get.assert_called_once_with(
        path="123456",
        access_token="secret-token",
        params={"fields": "images"},
    )


def test_selects_largest_photo_image() -> None:
    largest_url = (
        "https://scontent.example.fbcdn.net/large.jpg"
    )

    service, _ = make_service(
        {
            "images": [
                {
                    "source": (
                        "https://scontent.example.fbcdn.net/small.jpg"
                    ),
                    "width": 320,
                    "height": 320,
                },
                {
                    "source": largest_url,
                    "width": 1080,
                    "height": 1080,
                },
                {
                    "source": (
                        "https://scontent.example.fbcdn.net/medium.jpg"
                    ),
                    "width": 640,
                    "height": 640,
                },
            ],
        }
    )

    assert service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    ) == largest_url


def test_preserves_signed_photo_url() -> None:
    image_url = (
        "https://scontent.example.fbcdn.net/photo.jpg"
        "?signature=example&expires=123456"
    )

    service, _ = make_service(
        {
            "images": [
                {
                    "source": image_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    assert service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    ) == image_url


@pytest.mark.parametrize(
    "invalid_photo_id",
    [
        "",
        " ",
        "abc",
        "123/456",
        "../123",
        "123?fields=images",
        "123#fragment",
        "１２３",
        None,
        123,
    ],
)
def test_rejects_invalid_photo_id_before_http(
    invalid_photo_id: object,
) -> None:
    service, client = make_service({})

    with pytest.raises(ValueError, match="photo ID"):
        service.get_photo_image_url(
            photo_id=cast(str, invalid_photo_id),
            access_token="secret-token",
        )

    client.get.assert_not_called()


@pytest.mark.parametrize(
    "invalid_token",
    ["", " ", None, 123],
)
def test_rejects_invalid_access_token_before_http(
    invalid_token: object,
) -> None:
    service, client = make_service({})

    with pytest.raises(ValueError, match="access token"):
        service.get_photo_image_url(
            photo_id="123456",
            access_token=cast(str, invalid_token),
        )

    client.get.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"images": None},
        {"images": []},
        {"images": "invalid"},
        {"images": {}},
        {"images": [None]},
        {"images": [{}]},
        {
            "images": [
                {
                    "source": "",
                    "width": 1080,
                    "height": 1080,
                },
            ],
        },
        {
            "images": [
                {
                    "source": 123,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        },
        {
            "images": [
                {
                    "source": "http://example.com/photo.jpg",
                    "width": 1080,
                    "height": 1080,
                },
            ],
        },
    ],
)
def test_rejects_invalid_photo_image_response(
    response: dict,
) -> None:
    service, _ = make_service(response)

    with pytest.raises(ValueError, match="image URL"):
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )


@pytest.mark.parametrize(
    ("width", "height"),
    [
        (0, 1080),
        (1080, 0),
        (-1, 1080),
        (1080, -1),
        (True, 1080),
        (1080, True),
        ("1080", 1080),
        (1080, None),
        (1080.5, 1080),
    ],
)
def test_rejects_invalid_image_dimensions(
    width: object,
    height: object,
) -> None:
    service, _ = make_service(
        {
            "images": [
                {
                    "source": (
                        "https://scontent.example.fbcdn.net/photo.jpg"
                    ),
                    "width": width,
                    "height": height,
                },
            ],
        }
    )

    with pytest.raises(ValueError, match="image URL"):
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )


def test_skips_invalid_image_variants() -> None:
    valid_url = (
        "https://scontent.example.fbcdn.net/valid.jpg"
    )

    service, _ = make_service(
        {
            "images": [
                None,
                {},
                {
                    "source": "",
                    "width": 2048,
                    "height": 2048,
                },
                {
                    "source": valid_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    assert service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    ) == valid_url


def test_preserves_facebook_api_error() -> None:
    service, client = make_service({})

    error = FacebookApiError(
        message="Photo retrieval failed.",
        code=100,
    )

    client.get.side_effect = error

    with pytest.raises(FacebookApiError) as caught:
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )

    assert caught.value is error


@pytest.mark.parametrize(
    "image_url",
    [
        "https://fbcdn.net/photo.jpg",
        "https://scontent.fbcdn.net/photo.jpg",
        "https://scontent.example.fbcdn.net/photo.jpg",
        "https://SCONTENT.FBCDN.NET/photo.jpg",
        "https://scontent.fbcdn.net:443/photo.jpg",
        (
            "https://scontent.fbcdn.net/photo.jpg"
            "?signature=abc%2F123&expires=123456"
        ),
    ],
)
def test_accepts_trusted_facebook_cdn_urls(
    image_url: str,
) -> None:
    service, _ = make_service(
        {
            "images": [
                {
                    "source": image_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    assert service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    ) == image_url


@pytest.mark.parametrize(
    "image_url",
    [
        "https://example.com/photo.jpg",
        "https://evilfbcdn.net/photo.jpg",
        "https://fbcdn.net.example.com/photo.jpg",
        "https://scontent.fbcdn.net.example.com/photo.jpg",
        "https://fbcdn.net@evil.example/photo.jpg",
        "https://user@fbcdn.net/photo.jpg",
        "https://user:password@fbcdn.net/photo.jpg",
        "https://fbcdn.net:8443/photo.jpg",
        "https://fbcdn.net:abc/photo.jpg",
        "https://fbcdn.net/photo.jpg#fragment",
        "https://127.0.0.1/photo.jpg",
        "https://192.168.1.1/photo.jpg",
        "https://[::1]/photo.jpg",
        "https://localhost/photo.jpg",
        "https:///photo.jpg",
        "https://",
        "https://fbcdn.net",
        "https://fbcdn.net/",
        "https://fbcdn.net/photo.jpg ",
        "https://fbcdn.net/photo name.jpg",
        "https://fbcdn.net/photo\n.jpg",
        "https://fbcdn.net/photo\t.jpg",
        "https://fbcdn.net/photo\r.jpg",
        "https://fbcdn.net/photo\x00.jpg",
        "https://fbcdn.net\\photo.jpg",
        "https://fbcdn.net./photo.jpg",
        "https://.fbcdn.net/photo.jpg",
        "https://scontent..fbcdn.net/photo.jpg",
        "https://[invalid/photo.jpg",
        "https://fbcdn.net:/photo.jpg",
    ],
)
def test_rejects_unsafe_facebook_cdn_urls(
    image_url: str,
) -> None:
    service, _ = make_service(
        {
            "images": [
                {
                    "source": image_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    with pytest.raises(ValueError, match="image URL"):
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )


def test_skips_larger_untrusted_image_variant() -> None:
    trusted_url = (
        "https://scontent.fbcdn.net/trusted.jpg"
    )

    service, _ = make_service(
        {
            "images": [
                {
                    "source": (
                        "https://example.com/untrusted.jpg"
                    ),
                    "width": 2048,
                    "height": 2048,
                },
                {
                    "source": trusted_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    assert service.get_photo_image_url(
        photo_id="123456",
        access_token="secret-token",
    ) == trusted_url


def test_unsafe_image_url_is_not_exposed_in_error() -> None:
    unsafe_url = (
        "https://example.com/photo.jpg"
        "?signature=sensitive-value"
    )

    service, _ = make_service(
        {
            "images": [
                {
                    "source": unsafe_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    with pytest.raises(ValueError, match="image URL") as caught:
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )

    assert unsafe_url not in str(caught.value)
    assert "sensitive-value" not in str(caught.value)

@pytest.mark.parametrize(
    "image_url",
    [
        "https://fbcdn.net/photo%.jpg",
        "https://fbcdn.net/photo.jpg%2",
        "https://fbcdn.net/photo%GG.jpg",
        "https://fbcdn.net/photo.jpg?signature=%",
        "https://fbcdn.net/photo.jpg?signature=%2",
        "https://fbcdn.net/photo.jpg?signature=%GG",
    ],
)
def test_rejects_malformed_facebook_cdn_percent_escapes(
    image_url: str,
) -> None:
    service, _ = make_service(
        {
            "images": [
                {
                    "source": image_url,
                    "width": 1080,
                    "height": 1080,
                },
            ],
        }
    )

    with pytest.raises(ValueError, match="image URL"):
        service.get_photo_image_url(
            photo_id="123456",
            access_token="secret-token",
        )