"""Instagram publishing polling tests."""

from typing import cast
from unittest.mock import Mock, call
import pytest
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)


def test_wait_for_container_ready_finishes_immediately() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)

    result = service.wait_for_container_ready(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=3,
    )

    assert result == "FINISHED"
    client.get.assert_called_once_with(
        path="17890000000000001",
        access_token="test-access-token",
        params={"fields": "status_code"},
    )
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "statuses",
    [
        ["IN_PROGRESS", "FINISHED"],
        ["IN_PROGRESS", "IN_PROGRESS", "FINISHED"],
    ],
)
def test_wait_for_container_ready_retries_until_finished(
    statuses: list[str],
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.side_effect = [
        {"status_code": status}
        for status in statuses
    ]

    service = InstagramPublishingService(client)

    result = service.wait_for_container_ready(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=3,
    )

    assert result == "FINISHED"
    assert client.get.call_count == len(statuses)
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "status",
    ["ERROR", "EXPIRED"],
)
def test_wait_for_container_ready_stops_on_terminal_failure(
    status: str,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match=status):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
        )

    client.get.assert_called_once()
    client.post.assert_not_called()


def test_wait_for_container_ready_exhausts_attempts() -> None:
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "IN_PROGRESS"}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="IN_PROGRESS"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
        )

    assert client.get.call_count == 3
    client.post.assert_not_called()


@pytest.mark.parametrize(
    "max_attempts",
    [
        0,
        -1,
        True,
        False,
        1.5,
        "3",
        None,
    ],
)
def test_wait_for_container_ready_rejects_invalid_attempt_count(
    max_attempts: object,
) -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="max_attempts"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=cast(int, max_attempts),
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


def test_wait_for_container_ready_rejects_invalid_credentials() -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError):
        service.wait_for_container_ready(
            container_id="../123",
            access_token="test-access-token",
            max_attempts=3,
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


def test_wait_for_container_ready_propagates_api_error() -> None:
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
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
        )

    assert caught.value is error
    client.get.assert_called_once()
    client.post.assert_not_called()


def test_wait_for_container_ready_sleeps_between_checks() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.get.side_effect = [
        {"status_code": "IN_PROGRESS"},
        {"status_code": "IN_PROGRESS"},
        {"status_code": "FINISHED"},
    ]

    service = InstagramPublishingService(client)

    result = service.wait_for_container_ready(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=3,
        poll_interval_seconds=2.0,
        sleep=sleep,
    )

    assert result == "FINISHED"
    assert client.get.call_count == 3
    assert sleep.call_args_list == [
        call(2.0),
        call(2.0),
    ]


def test_wait_for_container_ready_does_not_sleep_on_immediate_success() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "FINISHED"}

    service = InstagramPublishingService(client)

    result = service.wait_for_container_ready(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=3,
        poll_interval_seconds=2.0,
        sleep=sleep,
    )

    assert result == "FINISHED"
    client.get.assert_called_once()
    sleep.assert_not_called()


@pytest.mark.parametrize(
    "status",
    ["ERROR", "EXPIRED"],
)
def test_wait_for_container_ready_does_not_sleep_on_terminal_failure(
    status: str,
) -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": status}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match=status):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
            poll_interval_seconds=2.0,
            sleep=sleep,
        )

    client.get.assert_called_once()
    sleep.assert_not_called()


def test_wait_for_container_ready_does_not_sleep_after_final_attempt() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "IN_PROGRESS"}

    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="IN_PROGRESS"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
            poll_interval_seconds=2.0,
            sleep=sleep,
        )

    assert client.get.call_count == 3
    assert sleep.call_args_list == [
        call(2.0),
        call(2.0),
    ]


def test_wait_for_container_ready_allows_zero_interval() -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    client.get.side_effect = [
        {"status_code": "IN_PROGRESS"},
        {"status_code": "FINISHED"},
    ]

    service = InstagramPublishingService(client)

    result = service.wait_for_container_ready(
        container_id="17890000000000001",
        access_token="test-access-token",
        max_attempts=2,
        poll_interval_seconds=0.0,
        sleep=sleep,
    )

    assert result == "FINISHED"
    assert client.get.call_count == 2
    sleep.assert_not_called()


@pytest.mark.parametrize(
    "poll_interval_seconds",
    [
        -1,
        True,
        False,
        "2",
        None,
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_wait_for_container_ready_rejects_invalid_poll_interval(
    poll_interval_seconds: object,
) -> None:
    sleep = Mock()
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="poll_interval_seconds"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
            poll_interval_seconds=cast(float, poll_interval_seconds),
            sleep=sleep,
        )

    client.get.assert_not_called()
    client.post.assert_not_called()
    sleep.assert_not_called()


def test_wait_for_container_ready_rejects_non_callable_sleep() -> None:
    client = Mock(spec=InstagramGraphClient)
    service = InstagramPublishingService(client)

    with pytest.raises(ValueError, match="sleep"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
            poll_interval_seconds=2.0,
            sleep=cast("Callable[[float], None]", "not-callable"),
        )

    client.get.assert_not_called()
    client.post.assert_not_called()


def test_wait_for_container_ready_propagates_sleep_error() -> None:
    sleep = Mock(side_effect=RuntimeError("Interrupted"))
    client = Mock(spec=InstagramGraphClient)
    client.get.return_value = {"status_code": "IN_PROGRESS"}

    service = InstagramPublishingService(client)

    with pytest.raises(RuntimeError, match="Interrupted"):
        service.wait_for_container_ready(
            container_id="17890000000000001",
            access_token="test-access-token",
            max_attempts=3,
            poll_interval_seconds=2.0,
            sleep=sleep,
        )

    client.get.assert_called_once()
    sleep.assert_called_once_with(2.0)
    client.post.assert_not_called()
