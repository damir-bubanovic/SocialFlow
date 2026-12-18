"""Shared automatic dismissal policy for transient UI notifications."""

from PySide6.QtCore import QObject, QTimer, Qt, Signal

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)


_TIMEOUT_MS = {
    NotificationSeverity.SUCCESS: 10_000,
    NotificationSeverity.INFO: 10_000,
    NotificationSeverity.WARNING: 20_000,
    NotificationSeverity.ERROR: 20_000,
    NotificationSeverity.PROGRESS: None,
}


def get_notification_timeout_ms(
    severity: NotificationSeverity,
) -> int | None:
    """Return the dismissal delay, or None for persistent progress."""
    return _TIMEOUT_MS[severity]


class NotificationDismissalTimer(QObject):
    """Own one restartable, single-shot notification timeout."""

    expired = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self.expired.emit)

    @property
    def is_active(self) -> bool:
        """Return whether automatic dismissal is scheduled."""
        return self._timer.isActive()

    def restart(self, severity: NotificationSeverity) -> None:
        """Cancel the old timeout and schedule the new one if needed."""
        self.stop()

        timeout_ms = get_notification_timeout_ms(severity)

        if timeout_ms is not None:
            self._timer.start(timeout_ms)

    def stop(self) -> None:
        """Cancel automatic dismissal."""
        self._timer.stop()