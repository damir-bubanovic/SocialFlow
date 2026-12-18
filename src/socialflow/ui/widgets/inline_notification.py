"""Reusable compact notification with an icon and dismissal controls."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.ui.icons import set_button_icon
from socialflow.ui.notification_appearance import (
    get_notification_appearance,
)
from socialflow.ui.notification_dismissal import (
    NotificationDismissalTimer,
)


class InlineNotificationWidget(QFrame):
    """Display one transient message within a page."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setObjectName("inline_notification")

        self.severity_icon = QLabel(self)
        self.severity_icon.setObjectName(
            "inline_notification_icon"
        )
        self.severity_icon.setFixedSize(QSize(18, 18))

        self.message_label = QLabel(self)
        self.message_label.setObjectName(
            "inline_notification_message"
        )
        self.message_label.setWordWrap(True)
        self.message_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.dismiss_button = QPushButton(self)
        self.dismiss_button.setObjectName(
            "inline_notification_dismiss"
        )
        self.dismiss_button.setFixedSize(24, 24)
        self.dismiss_button.setAutoDefault(False)
        self.dismiss_button.setDefault(False)
        self.dismiss_button.setToolTip(
            "Dismiss notification"
        )
        self.dismiss_button.setAccessibleName(
            "Dismiss notification"
        )
        self.dismiss_button.clicked.connect(
            self.clear_notification
        )

        self._dismissal_timer = NotificationDismissalTimer(
            self
        )
        self._dismissal_timer.expired.connect(
            self.clear_notification
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 6, 8, 6)
        layout.setSpacing(6)

        layout.addWidget(
            self.severity_icon,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )
        layout.addWidget(self.message_label, 1)
        layout.addWidget(
            self.dismiss_button,
            0,
            Qt.AlignmentFlag.AlignVCenter,
        )

        # Do not call an overridable clear method
        # during construction.
        self._clear_display()

    def text(self) -> str:
        """Return the displayed message."""
        return self.message_label.text()

    def show_notification(
        self,
        severity: NotificationSeverity,
        message: str,
    ) -> None:
        """Display a message and restart its dismissal timer."""
        appearance = get_notification_appearance(severity)

        self._dismissal_timer.stop()

        foreground = appearance.foreground
        background = appearance.background
        border = appearance.border

        self.message_label.setText(message)
        self.setProperty("status", severity.value)

        self.severity_icon.setPixmap(
            appearance.icon_pixmap(
                self.severity_icon.size()
            )
        )
        self.severity_icon.setAccessibleName(
            f"{severity.value.capitalize()} notification"
        )

        set_button_icon(
            self.dismiss_button,
            "close",
            color=QColor(foreground),
        )

        self.setStyleSheet(
            f"""
            QFrame#inline_notification {{
                color: {foreground};
                background-color: {background};
                border: 1px solid {border};
                border-radius: 6px;
            }}

            QLabel#inline_notification_icon {{
                border: none;
                background: transparent;
            }}

            QLabel#inline_notification_message {{
                color: {foreground};
                border: none;
                background: transparent;
                font-weight: 500;
            }}

            QPushButton#inline_notification_dismiss {{
                color: {foreground};
                border: none;
                background: transparent;
            }}

            QPushButton#inline_notification_dismiss:hover {{
                background-color: {border};
                border-radius: 4px;
            }}

            QPushButton#inline_notification_dismiss:focus {{
                border: 1px solid {foreground};
                border-radius: 4px;
            }}
            """
        )

        self._dismissal_timer.restart(severity)
        self.setVisible(True)

    def clear_notification(self) -> None:
        """Cancel automatic dismissal and clear the message."""
        self._dismissal_timer.stop()
        self._clear_display()

    def _clear_display(self) -> None:
        """Reset the visual presentation."""
        self.message_label.clear()
        self.severity_icon.clear()
        self.severity_icon.setAccessibleName("")
        self.setProperty("status", "")
        self.setStyleSheet("")

        set_button_icon(self.dismiss_button, "close")

        self.hide()