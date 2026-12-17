import pytest
from PySide6.QtCore import QSize, Qt

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.ui.icons import get_icon
from socialflow.ui.notification_widget import NotificationWidget


def make_notification(
    severity: NotificationSeverity = NotificationSeverity.INFO,
) -> Notification:
    return Notification(
        severity=severity,
        title="Operation result",
        message="Operation completed.",
        source="facebook",
    )


def test_widget_starts_empty(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    assert widget.notification is None
    assert widget.title_label.text() == ""
    assert widget.message_label.text() == ""
    assert widget.isHidden()


@pytest.mark.parametrize(
    "severity",
    list(NotificationSeverity),
)
def test_widget_supports_all_severities(
    qtbot,
    severity: NotificationSeverity,
) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    notification = make_notification(severity)
    widget.show_notification(notification)

    assert widget.notification is notification
    assert widget.title_label.text() == notification.title
    assert widget.message_label.text() == notification.message
    assert not widget.isHidden()
    assert "border-radius: 6px" in widget.styleSheet()


def test_widget_replaces_previous_notification(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification())

    second = Notification(
        severity=NotificationSeverity.ERROR,
        title="Publishing failed",
        message="Please reconnect your account.",
        source="wordpress",
    )

    widget.show_notification(second)

    assert widget.notification is second
    assert widget.title_label.text() == "Publishing failed"


def test_widget_does_not_display_technical_details(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    notification = Notification(
        severity=NotificationSeverity.ERROR,
        title="Connection failed",
        message="Please reconnect.",
        source="facebook",
        technical_details="HTTP 401, code 190",
    )

    widget.show_notification(notification)

    assert "HTTP 401" not in widget.title_label.text()
    assert "HTTP 401" not in widget.message_label.text()
    assert "HTTP 401" not in widget.styleSheet()


def test_widget_can_clear_notification(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification())
    widget.clear_notification()

    assert widget.notification is None
    assert widget.title_label.text() == ""
    assert widget.message_label.text() == ""
    assert widget.isHidden()


def test_dismiss_button_clears_notification(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification())
    widget.show()

    qtbot.mouseClick(
        widget.dismiss_button,
        Qt.MouseButton.LeftButton,
    )

    assert widget.notification is None
    assert widget.isHidden()

@pytest.mark.parametrize(
    "severity",
    list(NotificationSeverity),
)
def test_dismiss_button_uses_expected_icon(
    qtbot,
    severity: NotificationSeverity,
) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification(severity))

    button = widget.dismiss_button
    expected_size = QSize(18, 18)

    assert button.text() == "Dismiss"
    assert button.iconSize() == expected_size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(expected_size).toImage()
        == get_icon("close").pixmap(expected_size).toImage()
    )