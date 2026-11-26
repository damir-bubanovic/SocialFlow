
"""Thread-safe delivery of application notifications to Qt."""

from threading import Lock

from PySide6.QtCore import QObject, Qt, Signal, Slot

from socialflow.application.notifications.notification import Notification
from socialflow.application.notifications.notification_manager import (
    NotificationManager,
)


class NotificationBridge(QObject):
    """Forward manager notifications to the Qt GUI thread."""

    notification_received = Signal(object)
    _notification_queued = Signal(object)

    def __init__(
        self,
        manager: NotificationManager,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)

        if not isinstance(manager, NotificationManager):
            raise TypeError("manager must be a NotificationManager.")

        self._manager = manager
        self._state_lock = Lock()
        self._closed = False

        self._notification_queued.connect(
            self._deliver_notification,
            Qt.ConnectionType.QueuedConnection,
        )

        self._listener = self._queue_notification
        self._manager.subscribe(self._listener)

    def _queue_notification(self, notification: Notification) -> None:
        """Queue delivery unless shutdown has started."""
        with self._state_lock:
            if self._closed:
                return

            self._notification_queued.emit(notification)

    @Slot(object)
    def _deliver_notification(self, notification: Notification) -> None:
        """Deliver notifications only while the bridge is active."""
        with self._state_lock:
            if self._closed:
                return

        self.notification_received.emit(notification)

    def close(self) -> None:
        """Unsubscribe and prevent pending notification delivery."""
        with self._state_lock:
            if self._closed:
                return

            self._closed = True

        self._manager.unsubscribe(self._listener)
