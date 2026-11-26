from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import cast

import pytest

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.application.notifications.notification_manager import (
    NotificationListener,
    NotificationManager,
)


def make_notification(title: str = "Operation") -> Notification:
    return Notification(
        severity=NotificationSeverity.INFO,
        title=title,
        message="Operation completed.",
        source="accounts",
    )


def test_manager_starts_empty() -> None:
    manager = NotificationManager()

    assert manager.history == ()


def test_publish_stores_notification() -> None:
    manager = NotificationManager()
    notification = make_notification()

    manager.publish(notification)

    assert manager.history == (notification,)


def test_publish_preserves_order() -> None:
    manager = NotificationManager()
    first = make_notification("First")
    second = make_notification("Second")

    manager.publish(first)
    manager.publish(second)

    assert manager.history == (first, second)


def test_publish_notifies_subscribers() -> None:
    manager = NotificationManager()
    received: list[Notification] = []
    notification = make_notification()

    manager.subscribe(received.append)
    manager.publish(notification)

    assert received == [notification]


def test_duplicate_subscription_is_ignored() -> None:
    manager = NotificationManager()
    received: list[Notification] = []
    listener = received.append

    manager.subscribe(listener)
    manager.subscribe(listener)
    manager.publish(make_notification())

    assert len(received) == 1


def test_unsubscribe_stops_delivery() -> None:
    manager = NotificationManager()
    received: list[Notification] = []
    listener = received.append

    manager.subscribe(listener)
    manager.unsubscribe(listener)
    manager.publish(make_notification())

    assert received == []


def test_listener_failure_does_not_block_other_listeners() -> None:
    manager = NotificationManager()
    received: list[Notification] = []

    def failing_listener(_notification: Notification) -> None:
        raise RuntimeError("Subscriber failed.")

    manager.subscribe(failing_listener)
    manager.subscribe(received.append)

    notification = make_notification()
    manager.publish(notification)

    assert received == [notification]
    assert manager.history == (notification,)


def test_history_respects_limit() -> None:
    manager = NotificationManager(max_history=2)

    manager.publish(make_notification("First"))
    manager.publish(make_notification("Second"))
    manager.publish(make_notification("Third"))

    assert [item.title for item in manager.history] == [
        "Second",
        "Third",
    ]


def test_clear_removes_history() -> None:
    manager = NotificationManager()
    manager.publish(make_notification())

    manager.clear()

    assert manager.history == ()


def test_history_is_immutable_snapshot() -> None:
    manager = NotificationManager()
    snapshot = manager.history

    manager.publish(make_notification())

    assert snapshot == ()
    assert len(manager.history) == 1


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, "10"])
def test_invalid_history_limit_is_rejected(limit: object) -> None:
    with pytest.raises(ValueError):
        NotificationManager(max_history=cast(int, limit))


def test_invalid_notification_is_rejected() -> None:
    manager = NotificationManager()

    with pytest.raises(TypeError):
        manager.publish(cast(Notification, None))


def test_invalid_listener_is_rejected() -> None:
    manager = NotificationManager()

    with pytest.raises(TypeError):
        manager.subscribe(cast(NotificationListener, None))


def test_unsubscribe_during_delivery_skips_removed_listener() -> None:
    manager = NotificationManager()
    received: list[Notification] = []

    def first_listener(_notification: Notification) -> None:
        manager.unsubscribe(second_listener)

    def second_listener(notification: Notification) -> None:
        received.append(notification)

    manager.subscribe(first_listener)
    manager.subscribe(second_listener)

    manager.publish(make_notification())

    assert received == []


def test_concurrent_publishing_preserves_history() -> None:
    """Concurrent publishers must not lose notifications."""
    manager = NotificationManager(max_history=200)

    def publish_batch(worker_id: int) -> None:
        for index in range(20):
            manager.publish(
                make_notification(f"{worker_id}-{index}")
            )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(publish_batch, range(8)))

    history = manager.history

    assert len(history) == 160
    assert len({item.title for item in history}) == 160


def test_concurrent_publishing_delivers_to_subscriber() -> None:
    """Concurrent notifications must reach a registered listener."""
    manager = NotificationManager(max_history=200)
    received: list[Notification] = []
    received_lock = Lock()

    def listener(notification: Notification) -> None:
        with received_lock:
            received.append(notification)

    manager.subscribe(listener)

    def publish_batch(worker_id: int) -> None:
        for index in range(20):
            manager.publish(
                make_notification(f"{worker_id}-{index}")
            )

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(publish_batch, range(8)))

    assert len(received) == 160
    assert len({item.title for item in received}) == 160


def test_subscriber_can_access_manager_during_delivery() -> None:
    """Subscriber callbacks may safely access manager state."""
    manager = NotificationManager()
    observed_history: list[tuple[Notification, ...]] = []

    def listener(_notification: Notification) -> None:
        observed_history.append(manager.history)

    manager.subscribe(listener)

    notification = make_notification()
    manager.publish(notification)

    assert observed_history == [(notification,)]
