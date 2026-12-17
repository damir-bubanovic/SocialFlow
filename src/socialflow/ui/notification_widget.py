
"""Reusable notification display for SocialFlow."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.ui.icons import set_button_icon


class NotificationWidget(QFrame):
    """Display one application notification."""

    _COLORS = {
        NotificationSeverity.SUCCESS: (
            "#166534", "#dcfce7", "#86efac"
        ),
        NotificationSeverity.ERROR: (
            "#991b1b", "#fee2e2", "#fca5a5"
        ),
        NotificationSeverity.WARNING: (
            "#92400e", "#fef3c7", "#fcd34d"
        ),
        NotificationSeverity.INFO: (
            "#1e40af", "#dbeafe", "#93c5fd"
        ),
        NotificationSeverity.PROGRESS: (
            "#374151", "#f3f4f6", "#d1d5db"
        ),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._notification: Notification | None = None

        self.title_label = QLabel(self)
        self.title_label.setObjectName("notification_title")
        self.title_label.setWordWrap(True)

        self.message_label = QLabel(self)
        self.message_label.setObjectName("notification_message")
        self.message_label.setWordWrap(True)

        self.dismiss_button = QPushButton("Dismiss", self)
        self.dismiss_button.setObjectName("notification_dismiss")
        self.dismiss_button.clicked.connect(self.clear_notification)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(4)
        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.message_label)

        content_layout = QHBoxLayout(self)
        content_layout.addLayout(text_layout, 1)
        content_layout.addWidget(
            self.dismiss_button,
            0,
            Qt.AlignmentFlag.AlignTop,
        )

        self.setObjectName("notification_widget")
        self.clear_notification()

    @property
    def notification(self) -> Notification | None:
        """Return the currently displayed notification."""
        return self._notification

    def show_notification(self, notification: Notification) -> None:
        """Display a structured application notification."""
        if not isinstance(notification, Notification):
            raise TypeError("notification must be a Notification.")

        self._notification = notification

        self.title_label.setText(notification.title)
        self.message_label.setText(notification.message)

        foreground, background, border = self._COLORS[
            notification.severity
        ]

        set_button_icon(
            self.dismiss_button,
            "close",
            color=QColor(foreground),
        )

        self.setStyleSheet(
            f"""
            QFrame#notification_widget {{
                color: {foreground};
                background-color: {background};
                border: 1px solid {border};
                border-radius: 6px;
            }}
            QLabel#notification_title {{
                color: {foreground};
                font-weight: bold;
                border: none;
                background: transparent;
            }}
            QLabel#notification_message {{
                color: {foreground};
                border: none;
                background: transparent;
            }}
            QPushButton#notification_dismiss {{
                color: {foreground};
                background: transparent;
                border: none;
                padding: 4px;
            }}
            """
        )

        self.setVisible(True)

    def clear_notification(self) -> None:
        """Clear and hide the displayed notification."""
        self._notification = None
        self.title_label.clear()
        self.message_label.clear()
        self.setStyleSheet("")
        set_button_icon(self.dismiss_button, "close")
        self.hide()
