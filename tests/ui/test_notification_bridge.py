from threading import Thread, get_ident
from typing import cast

from PySide6.QtCore import QObject, Slot

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.application.notifications.notification_manager import (
    NotificationManager,
)
from socialflow.ui.notification_bridge import NotificationBridge


def make_notification() -> Notification:
    return Notification(
        severity=NotificationSeverity.INFO,
        title="Background operation",
        message="Operation completed.",
        source="facebook",
    )


class NotificationReceiver(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.received: list[Notification] = []
        self.thread_ids: list[int] = []

    @Slot(object)
    def receive(self, notification: Notification) -> None:
        self.received.append(notification)
        self.thread_ids.append(get_ident())


def test_bridge_delivers_notification(qtbot) -> None:
    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)

    notification = make_notification()
    manager.publish(notification)

    qtbot.waitUntil(lambda: len(receiver.received) == 1)

    assert receiver.received == [notification]

    bridge.close()


def test_bridge_delivers_from_worker_on_gui_thread(qtbot) -> None:
    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)

    gui_thread_id = get_ident()
    worker_thread_ids: list[int] = []
    notification = make_notification()

    def publish_from_worker() -> None:
        worker_thread_ids.append(get_ident())
        manager.publish(notification)

    worker = Thread(target=publish_from_worker)
    worker.start()
    worker.join(timeout=5)

    assert not worker.is_alive()

    qtbot.waitUntil(lambda: len(receiver.received) == 1)

    assert receiver.received == [notification]
    assert receiver.thread_ids == [gui_thread_id]
    assert worker_thread_ids[0] != gui_thread_id

    bridge.close()


def test_bridge_close_prevents_delivery(qtbot) -> None:
    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)
    bridge.close()

    manager.publish(make_notification())
    qtbot.wait(20)

    assert receiver.received == []


def test_bridge_close_is_idempotent() -> None:
    manager = NotificationManager()
    bridge = NotificationBridge(manager)

    bridge.close()
    bridge.close()


def test_bridge_rejects_invalid_manager() -> None:
    import pytest

    with pytest.raises(TypeError):
        NotificationBridge(cast(NotificationManager, None))


def test_bridge_discards_notification_queued_before_close(qtbot) -> None:
    """Queued notifications must not appear after shutdown."""
    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)

    notification = make_notification()

    manager.publish(notification)
    bridge.close()

    qtbot.wait(20)

    assert receiver.received == []
    assert manager.history == (notification,)


def test_bridge_close_blocks_late_worker_notifications(qtbot) -> None:
    """A worker publishing after close must not reach the GUI."""
    from threading import Event

    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)

    start = Event()
    notification = make_notification()

    def publish_from_worker() -> None:
        if start.wait(timeout=5):
            manager.publish(notification)

    worker = Thread(target=publish_from_worker)
    worker.start()

    try:
        bridge.close()
        start.set()

        worker.join(timeout=5)
        assert not worker.is_alive()

        qtbot.wait(20)

        assert receiver.received == []
        assert manager.history == (notification,)
    finally:
        start.set()
        worker.join(timeout=5)
        bridge.close()


def test_bridge_ignores_captured_callback_after_close(qtbot) -> None:
    """A callback captured before unsubscribe must remain harmless."""
    manager = NotificationManager()
    bridge = NotificationBridge(manager)
    receiver = NotificationReceiver()

    bridge.notification_received.connect(receiver.receive)

    notification = make_notification()
    callback = bridge._queue_notification

    bridge.close()
    callback(notification)

    qtbot.wait(20)

    assert receiver.received == []


def test_bridge_close_removes_registered_listener(qtbot) -> None:
    """Closing a bridge must release its manager subscription."""
    manager = NotificationManager()
    bridge = NotificationBridge(manager)

    try:
        assert len(manager._listeners) == 1

        bridge.close()

        assert manager._listeners == []

        bridge.close()

        assert manager._listeners == []
    finally:
        bridge.close()
