"""Instagram publishing containers tests."""

from unittest.mock import (
    Mock,
)
import pytest
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)


def test_create_image_container_uses_instagram_graph_api() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}

    service = InstagramPublishingService(client)

    container_id = service.create_image_container(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        caption="Test Instagram caption",
    )

    assert container_id == "17890000000000001"

    client.post.assert_called_once_with(
        path="123456789/media",
        access_token="test-access-token",
        params={
            "image_url": "https://example.com/photo.jpg",
            "caption": "Test Instagram caption",
        },
    )


@pytest.mark.parametrize(
    "instagram_user_id,access_token,image_url",
    [
        ("", "token", "https://example.com/photo.jpg"),
        ("123456789", "", "https://example.com/photo.jpg"),
        ("123456789", "token", ""),
        ("123456789", "token", "file:///tmp/photo.jpg"),
        ("123456789", "token", "http://example.com/photo.jpg"),
    ],
)
def test_create_image_container_rejects_invalid_inputs(
    instagram_user_id: str,
    access_token: str,
    image_url: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.create_image_container(
            instagram_user_id=instagram_user_id,
            access_token=access_token,
            image_url=image_url,
            caption="Test caption",
        )

    client.post.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"id": ""},
        {"id": None},
        {"id": 12345},
        {"id": "   "},
        {"id": "abc"},
        {"id": "123_456"},
        {"id": "123/456"},
        {"id": "123?fields=id"},
        {"id": "123 456"},
        {"id": "+123"},
        {"id": "-123"},
        {"id": "１２３"},
    ],
)
def test_create_image_container_rejects_invalid_response(
    response: dict,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = response

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="container ID"):
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )


@pytest.mark.parametrize(
    "instagram_user_id",
    [
        "123/456",
        "../123",
        "123?fields=id",
        "123#fragment",
        "123 456",
        "123\\456",
        "https://example.com",
        "１２３",
    ],
)
def test_create_image_container_rejects_unsafe_user_ids(
    instagram_user_id: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.create_image_container(
            instagram_user_id=instagram_user_id,
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    client.post.assert_not_called()


@pytest.mark.parametrize(
    "image_url",
    [
        "https://example.com:invalid/photo.jpg",
        "https://example.com:99999/photo.jpg",
        "https://example.com/photo.jpg#fragment",
        "https://example.com/photo.jpg?token=secret",
        "https://localhost/photo.jpg",
        "https://127.0.0.1/photo.jpg",
        "https://192.168.1.10/photo.jpg",
        "https://10.0.0.1/photo.jpg",
        "https://172.16.0.1/photo.jpg",
        "https://[::1]/photo.jpg",
        "https://169.254.169.254/photo.jpg",
        "https://user:password@example.com/photo.jpg",
        "https://example.com\\@localhost/photo.jpg",
        "https://[invalid/photo.jpg",
    ],
)
def test_create_image_container_rejects_unsafe_image_urls(
    image_url: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url=image_url,
        )

    client.post.assert_not_called()


@pytest.mark.parametrize(
    "image_url",
    [
        (
            "https://scontent.fbcdn.net/photo.jpg"
            "?signature=abc123&expires=123456"
        ),
        (
            "https://scontent.example.fbcdn.net/photo.jpg"
            "?signature=abc%2F123&expires=123456"
        ),
        (
            "https://SCONTENT.FBCDN.NET/photo.jpg"
            "?signature=abc123"
        ),
        (
            "https://scontent.fbcdn.net:443/photo.jpg"
            "?signature=abc123"
        ),
    ],
)
def test_create_image_container_accepts_signed_facebook_cdn_url(
    image_url: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}

    service = InstagramPublishingService(client)

    result = service.create_image_container(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url=image_url,
        caption="Facebook-hosted Instagram photo",
    )

    assert result == "17890000000000001"

    client.post.assert_called_once_with(
        path="123456789/media",
        access_token="test-access-token",
        params={
            "image_url": image_url,
            "caption": "Facebook-hosted Instagram photo",
        },
    )


@pytest.mark.parametrize(
    "image_url",
    [
        "https://example.com/photo.jpg?signature=abc123",
        "https://evilfbcdn.net/photo.jpg?signature=abc123",
        "https://fbcdn.net.example.com/photo.jpg?signature=abc123",
        "https://fbcdn.net@evil.example/photo.jpg?signature=abc123",
        "https://user:password@fbcdn.net/photo.jpg?signature=abc123",
        "https://fbcdn.net:8443/photo.jpg?signature=abc123",
        "https://fbcdn.net/photo.jpg?signature=abc123#fragment",
        "https://localhost/photo.jpg?signature=abc123",
        "https://127.0.0.1/photo.jpg?signature=abc123",
        "https://fbcdn.net./photo.jpg?signature=abc123",
        "https://.fbcdn.net/photo.jpg?signature=abc123",
        "https://scontent..fbcdn.net/photo.jpg?signature=abc123",
        "https://fbcdn.net/photo name.jpg?signature=abc123",
        "https://fbcdn.net/photo\n.jpg?signature=abc123",
        "https://fbcdn.net/photo\x00.jpg?signature=abc123",
        "https://fbcdn.net\\photo.jpg?signature=abc123",
        "https://fbcdn.net/?signature=abc123",
        "http://fbcdn.net/photo.jpg?signature=abc123",
    ],
)
def test_create_image_container_rejects_unsafe_signed_urls(
    image_url: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url=image_url,
        )

    client.post.assert_not_called()


def test_create_image_container_does_not_expose_signed_url_in_error() -> None:
    image_url = (
        "https://example.com/photo.jpg"
        "?signature=sensitive-value"
    )

    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError) as caught:
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url=image_url,
        )

    assert image_url not in str(caught.value)
    assert "sensitive-value" not in str(caught.value)

    client.post.assert_not_called()


@pytest.mark.parametrize(
    "status",
    [
        "IN_PROGRESS",
        "FINISHED",
        "ERROR",
        "EXPIRED",
    ],
)
def test_get_container_status_returns_valid_status(
    status: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    result = service.get_container_status(
        container_id="17890000000000001",
        access_token="test-access-token",
    )

    assert result == status

    client.get.assert_called_once_with(
        path="17890000000000001",
        access_token="test-access-token",
        params={"fields": "status_code"},
    )


@pytest.mark.parametrize(
    "container_id,access_token",
    [
        ("", "token"),
        ("123/456", "token"),
        ("../123", "token"),
        ("123?fields=id", "token"),
        ("123#fragment", "token"),
        ("123 456", "token"),
        ("１２３", "token"),
        ("123456789", ""),
        ("123456789", "   "),
    ],
)
def test_get_container_status_rejects_invalid_inputs(
    container_id: str,
    access_token: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.get_container_status(
            container_id=container_id,
            access_token=access_token,
        )

    client.get.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"status_code": None},
        {"status_code": ""},
        {"status_code": 123},
        {"status_code": "UNKNOWN"},
        {"status_code": "finished"},
    ],
)
def test_get_container_status_rejects_invalid_response(
    response: dict,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = response

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="status"):
        service.get_container_status(
            container_id="17890000000000001",
            access_token="test-access-token",
        )


def test_get_container_status_propagates_api_errors() -> None:
    from socialflow.modules.instagram.api.instagram_api_error import (
        InstagramApiError,
    )

    client = Mock(spec=InstagramGraphClient)
    error = InstagramApiError(
        message="Instagram request failed.",
        status_code=503,
        is_transient=True,
    )
    client.get.side_effect = error

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramApiError) as caught:
        service.get_container_status(
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    assert caught.value is error
    client.get.assert_called_once()


@pytest.mark.parametrize(
    "image_url",
    [
        "https://example.com:/photo.jpg",
        "https://example.com/photo.jpg#",
        " https://example.com/photo.jpg",
        "https://example.com/photo.jpg ",
        "https://example.com/photo\x7f.jpg",
        "https://example.com/photo\u00a0.jpg",
        "https://example%2ecom/photo.jpg",
        "https://example.com/photo%.jpg",
        "https://example.com/photo.jpg%2",
        "https://example.com/photo%GG.jpg",
    ],
)
def test_create_image_container_rejects_ambiguous_image_urls(
    image_url: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="Instagram image URL"):
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url=image_url,
        )

    client.post.assert_not_called()

def test_require_account_access_verifies_instagram_identity() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {
        "id": "123456789",
        "username": "test_account",
    }

    service = InstagramPublishingService(client)

    service.require_account_access(
        instagram_user_id="123456789",
        access_token="test-access-token",
    )

    client.get.assert_called_once_with(
        path="123456789",
        access_token="test-access-token",
        params={"fields": "id,username"},
    )
    client.post.assert_not_called()


def test_require_account_access_rejects_identity_mismatch() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {
        "id": "987654321",
        "username": "different_account",
    }

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramAccountAccessError):
        service.require_account_access(
            instagram_user_id="123456789",
            access_token="test-access-token",
        )

    client.get.assert_called_once()
    client.post.assert_not_called()

def test_create_image_container_rejects_oversized_caption():
    client = Mock(spec=InstagramGraphClient)

    service = InstagramPublishingService(client)

    with pytest.raises(
        ValueError,
        match="maximum of 2200 characters",
    ):
        service.create_image_container(
            instagram_user_id="123456789",
            access_token="test-token",
            image_url="https://example.com/photo.jpg",
            caption="a" * 2201,
        )

    client.post.assert_not_called()