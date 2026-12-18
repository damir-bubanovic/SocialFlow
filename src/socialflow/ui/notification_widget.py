"""Reusable notification display for SocialFlow."""

from PySide6.QtCore import QSize, Qt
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
)
from socialflow.ui.icons import set_button_icon
from socialflow.ui.notification_appearance import (
    get_notification_appearance,
)
from socialflow.ui.notification_dismissal import (
    NotificationDismissalTimer,
)


class NotificationWidget(QFrame):
    """Display one application notification."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._notification: Notification | None = None

        self._dismissal_timer = NotificationDismissalTimer(self)
        self._dismissal_timer.expired.connect(self.clear_notification)

        self.severity_icon = QLabel(self)
        self.severity_icon.setObjectName("notification_icon")
        self.severity_icon.setFixedSize(QSize(20, 20))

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
        content_layout.addWidget(
            self.severity_icon,
            0,
            Qt.AlignmentFlag.AlignTop,
        )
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

        self._dismissal_timer.stop()
        self._notification = notification

        self.title_label.setText(notification.title)
        self.message_label.setText(notification.message)

        appearance = get_notification_appearance(
            notification.severity
        )

        foreground = appearance.foreground
        background = appearance.background
        border = appearance.border

        self.severity_icon.setPixmap(
            appearance.icon_pixmap(self.severity_icon.size())
        )

        self.severity_icon.setAccessibleName(
            f"{notification.severity.value.capitalize()} notification"
        )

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
            QLabel#notification_icon {{
                border: none;
                background: transparent;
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

        self._dismissal_timer.restart(notification.severity)
        self.setVisible(True)

    def clear_notification(self) -> None:
        """Clear and hide the displayed notification."""
        self._dismissal_timer.stop()
        self._notification = None

        self.severity_icon.clear()
        self.severity_icon.setAccessibleName("")

        self.title_label.clear()
        self.message_label.clear()

        self.setStyleSheet("")
        set_button_icon(self.dismiss_button, "close")
        self.hide()