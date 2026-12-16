"""Instagram publishing workflow tests."""

from collections.abc import Callable
from typing import cast
from unittest.mock import Mock, call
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


def test_publish_image_success() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        caption="Test caption",
    )

    assert result == "17900000000000001"

    assert client.post.call_args_list == [
        call(
            path="123456789/media",
            access_token="test-access-token",
            params={
                "image_url": "https://example.com/photo.jpg",
                "caption": "Test caption",
            },
        ),
        call(
            path="123456789/media_publish",
            access_token="test-access-token",
            params={
                "creation_id": "17890000000000001",
            },
        ),
    ]

    assert client.get.call_count == 2


@pytest.mark.parametrize(
    "status",
    [
        "ERROR",
        "EXPIRED",
    ],
)
def test_publish_image_rejects_unfinished_container(
    status: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="FINISHED"):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    client.get.assert_called_once()
    client.post.assert_called_once_with(
        path="123456789/media",
        access_token="test-access-token",
        params={
            "image_url": "https://example.com/photo.jpg",
            "caption": "",
        },
    )


def test_publish_image_rejects_invalid_input_before_api_calls() -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.publish_image(
            instagram_user_id="123/456",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


def test_publish_image_propagates_creation_api_error() -> None:
    from socialflow.modules.instagram.api.instagram_api_error import (
        InstagramApiError,
    )

    client = Mock(spec=InstagramGraphClient)
    error = InstagramApiError(
        message="Container creation failed.",
        status_code=503,
        is_transient=True,
    )
    client.post.side_effect = error

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramApiError) as caught:
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    assert caught.value is error
    client.get.assert_not_called()
    client.post.assert_called_once()


def test_publish_image_propagates_status_api_error() -> None:
    from socialflow.modules.instagram.api.instagram_api_error import (
        InstagramApiError,
    )

    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}

    error = InstagramApiError(
        message="Status request failed.",
        status_code=503,
        is_transient=True,
    )
    client.get.side_effect = error

    service = InstagramPublishingService(client)

    with pytest.raises(InstagramApiError) as caught:
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    assert caught.value is error
    client.get.assert_called_once()
    client.post.assert_called_once()


def test_publish_image_reports_uncertain_publication() -> None:
    client = Mock(spec=InstagramGraphClient)

    error = InstagramApiError(
        message="Publishing failed.",
        status_code=500,
        is_transient=True,
    )

    client.post.side_effect = [
        {"id": "17890000000000001"},
        error,
    ]
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)

    with pytest.raises(PublicationOutcomeUnknownError):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    assert client.get.call_count == 2
    assert client.post.call_count == 2


def test_publish_image_uses_container_ready_waiter() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)
    service.wait_for_container_ready = Mock(return_value="FINISHED")

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        caption="Test caption",
    )

    assert result == "17900000000000001"
    kwargs = service.wait_for_container_ready.call_args.kwargs

    assert kwargs["container_id"] == "17890000000000001"
    assert kwargs["access_token"] == "test-access-token"
    assert kwargs["max_attempts"] == 3
    assert kwargs["poll_interval_seconds"] == 2.0
    assert callable(kwargs["sleep"])
    client.post.assert_called_with(
        path="123456789/media_publish",
        access_token="test-access-token",
        params={"creation_id": "17890000000000001"},
    )


def test_publish_image_polls_until_container_finished() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.side_effect = [
        {"status_code": "IN_PROGRESS"},
        {"status_code": "FINISHED"},
        {"status_code": "FINISHED"},
    ]

    service = InstagramPublishingService(client)

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        caption="Test caption",
        sleep=sleep,
    )

    assert result == "17900000000000001"
    assert client.get.call_count == 3
    assert client.post.call_count == 2
    sleep.assert_called_once_with(2.0)


def test_publish_image_stops_after_polling_exhausted() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}
    client.get.return_value = {"status_code": "IN_PROGRESS"}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="IN_PROGRESS"):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
            sleep=sleep,
        )

    assert client.get.call_count == 3
    client.post.assert_called_once()
    assert sleep.call_args_list == [
        call(2.0),
        call(2.0),
    ]


@pytest.mark.parametrize(
    "status",
    ["ERROR", "EXPIRED"],
)
def test_publish_image_stops_on_terminal_container_status(
    status: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match=status):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
        )

    client.get.assert_called_once()
    client.post.assert_called_once()


def test_publish_image_passes_polling_configuration_to_waiter() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)
    service.wait_for_container_ready = Mock(return_value="FINISHED")

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        caption="Test caption",
        max_attempts=5,
        poll_interval_seconds=2.0,
        sleep=sleep,
    )

    assert result == "17900000000000001"
    service.wait_for_container_ready.assert_called_once_with(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=5,
        poll_interval_seconds=2.0,
        sleep=sleep,
    )


def test_publish_image_uses_production_polling_defaults() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)
    service.wait_for_container_ready = Mock(return_value="FINISHED")

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
    )

    assert result == "17900000000000001"

    kwargs = service.wait_for_container_ready.call_args.kwargs

    assert kwargs["container_id"] == "17890000000000001"
    assert kwargs["access_token"] == "test-access-token"
    assert kwargs["max_attempts"] == 3
    assert kwargs["poll_interval_seconds"] == 2.0
    assert callable(kwargs["sleep"])


def test_publish_image_waits_between_processing_checks() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.post.side_effect = [
        {"id": "17890000000000001"},
        {"id": "17900000000000001"},
    ]
    client.get.side_effect = [
        {"status_code": "IN_PROGRESS"},
        {"status_code": "IN_PROGRESS"},
        {"status_code": "FINISHED"},
        {"status_code": "FINISHED"},
    ]

    service = InstagramPublishingService(client)

    result = service.publish_image(
        instagram_user_id="123456789",
        access_token="test-access-token",
        image_url="https://example.com/photo.jpg",
        max_attempts=4,
        poll_interval_seconds=2.0,
        sleep=sleep,
    )

    assert result == "17900000000000001"
    assert client.get.call_count == 4
    assert client.post.call_count == 2
    assert sleep.call_args_list == [
        call(2.0),
        call(2.0),
    ]


def test_publish_image_uses_custom_attempt_limit() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.post.return_value = {"id": "17890000000000001"}
    client.get.return_value = {"status_code": "IN_PROGRESS"}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="IN_PROGRESS"):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
            max_attempts=2,
            poll_interval_seconds=1.5,
            sleep=sleep,
        )

    assert client.get.call_count == 2
    client.post.assert_called_once()
    sleep.assert_called_once_with(1.5)


@pytest.mark.parametrize(
    "max_attempts,poll_interval_seconds",
    [
        (0, 2.0),
        (-1, 2.0),
        (True, 2.0),
        (3, -1.0),
        (3, float("nan")),
        (3, float("inf")),
    ],
)
def test_publish_image_rejects_invalid_polling_configuration_before_api(
    max_attempts: object,
    poll_interval_seconds: object,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
            max_attempts=cast(int, max_attempts),
            poll_interval_seconds=cast(float, poll_interval_seconds),
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


def test_publish_image_rejects_invalid_sleep_before_api() -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="sleep"):
        service.publish_image(
            instagram_user_id="123456789",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
            max_attempts=3,
            poll_interval_seconds=2.0,
            sleep=cast(Callable[[float], None], "not-callable"),
        )

    client.get.assert_not_called()
    client.post.assert_not_called()
