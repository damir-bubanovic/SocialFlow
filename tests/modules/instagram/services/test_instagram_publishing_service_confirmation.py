"""Instagram publishing confirmation tests."""

from http.client import IncompleteRead
from unittest.mock import (
    Mock,
)
import pytest
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)


def test_publish_media_container_success() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}
    client.post.return_value = {"id": "17900000000000001"}

    service = InstagramPublishingService(client)

    result = service.publish_media_container(
        instagram_user_id="123456789",
        container_id="17890000000000001",
        access_token="test-access-token",
    )

    assert result == "17900000000000001"

    client.get.assert_called_once_with(
        path="17890000000000001",
        access_token="test-access-token",
        params={"fields": "status_code"},
    )

    client.post.assert_called_once_with(
        path="123456789/media_publish",
        access_token="test-access-token",
        params={"creation_id": "17890000000000001"},
    )


@pytest.mark.parametrize(
    "status",
    [
        "IN_PROGRESS",
        "ERROR",
        "EXPIRED",
    ],
)
def test_publish_media_container_rejects_unfinished_container(
    status: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="FINISHED"):
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    client.get.assert_called_once()
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "instagram_user_id,container_id,access_token",
    [
        ("", "17890000000000001", "token"),
        ("123/456", "17890000000000001", "token"),
        ("１２３", "17890000000000001", "token"),
        ("123456789", "", "token"),
        ("123456789", "../123", "token"),
        ("123456789", "123?fields=id", "token"),
        ("123456789", "１２３", "token"),
        ("123456789", "17890000000000001", ""),
        ("123456789", "17890000000000001", "   "),
    ],
)
def test_publish_media_container_rejects_invalid_inputs(
    instagram_user_id: str,
    container_id: str,
    access_token: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.publish_media_container(
            instagram_user_id=instagram_user_id,
            container_id=container_id,
            access_token=access_token,
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"id": None},
        {"id": ""},
        {"id": "   "},
        {"id": 123},
        {"id": "123/456"},
        {"id": "１２３"},
    ],
)
def test_publish_media_container_rejects_invalid_response(
    response: dict,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}
    client.post.return_value = response

    service = InstagramPublishingService(client)

    with pytest.raises(
            PublicationOutcomeUnknownError,
            match="media ID",
    ):
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    client.get.assert_called_once()
    client.post.assert_called_once()


def test_publish_media_container_propagates_status_api_error() -> None:
    from socialflow.modules.instagram.api.instagram_api_error import (
        InstagramApiError,
    )

    client = Mock(spec=InstagramGraphClient)
    error = InstagramApiError(
        message="Status request failed.",
        status_code=503,
        is_transient=True,
    )
    client.get.side_effect = error

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramApiError) as caught:
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    assert caught.value is error
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "status_code,code",
    [
        (None, None),
        (500, 2),
        (502, None),
        (503, 4),
        (504, None),
        (408, None),
        (200, None),
        (200, 100),
        (201, None),
        (400, None),
        (401, None),
        (403, None),
        (429, None),
    ],
)
def test_publish_media_container_reports_uncertain_api_outcome(
    status_code: int | None,
    code: int | None,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}

    client.post.side_effect = InstagramApiError(
        message="Sensitive diagnostic: secret-access-token",
        status_code=status_code,
        code=code,
    )

    service = InstagramPublishingService(client)

    with pytest.raises(PublicationOutcomeUnknownError) as caught:
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="secret-access-token",
        )

    assert "secret-access-token" not in str(caught.value)

    client.get.assert_called_once()
    client.post.assert_called_once_with(
        path="123456789/media_publish",
        access_token="secret-access-token",
        params={"creation_id": "17890000000000001"},
    )


@pytest.mark.parametrize(
    "status_code,code",
    [
        (400, 100),
        (401, 190),
        (403, 200),
        (429, 4),
    ],
)
def test_publish_media_container_preserves_confirmed_api_rejection(
    status_code: int,
    code: int,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}

    error = InstagramApiError(
        message="Instagram publication rejected.",
        status_code=status_code,
        code=code,
    )

    client.post.side_effect = error

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramApiError) as caught:
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    assert caught.value is error
    assert caught.value.status_code == status_code
    assert caught.value.code == code

    client.get.assert_called_once()
    client.post.assert_called_once()


def test_publish_media_container_reports_interrupted_response() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}
    client.post.side_effect = IncompleteRead(b'{"id":')

    service = InstagramPublishingService(client)

    with pytest.raises(PublicationOutcomeUnknownError):
        service.publish_media_container(
            instagram_user_id="123456789",
            container_id="17890000000000001",
            access_token="test-access-token",
        )

    client.get.assert_called_once()
    client.post.assert_called_once()
