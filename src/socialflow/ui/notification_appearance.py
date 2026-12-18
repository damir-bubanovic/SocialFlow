"""Shared visual appearance for application and inline notifications."""

from dataclasses import dataclass

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QPixmap

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.ui.icons import get_icon


@dataclass(frozen=True, slots=True)
class NotificationAppearance:
    """Visual properties for a notification severity."""

    foreground: str
    background: str
    border: str
    icon_name: str

    def icon_pixmap(self, size: QSize) -> QPixmap:
        """Render the severity icon in its corresponding color."""
        return get_icon(
            self.icon_name,
            color=QColor(self.foreground),
        ).pixmap(size)


_APPEARANCES = {
    NotificationSeverity.SUCCESS: NotificationAppearance(
        "#166534", "#dcfce7", "#86efac", "status-success",
    ),
    NotificationSeverity.ERROR: NotificationAppearance(
        "#991b1b", "#fee2e2", "#fca5a5", "status-error",
    ),
    NotificationSeverity.WARNING: NotificationAppearance(
        "#92400e", "#fef3c7", "#fcd34d", "status-warning",
    ),
    NotificationSeverity.INFO: NotificationAppearance(
        "#1e40af", "#dbeafe", "#93c5fd", "info",
    ),
    NotificationSeverity.PROGRESS: NotificationAppearance(
        "#374151", "#f3f4f6", "#d1d5db", "status-progress",
    ),
}


def get_notification_appearance(
    severity: NotificationSeverity,
) -> NotificationAppearance:
    """Return the shared appearance for a notification severity."""
    return _APPEARANCES[severity]