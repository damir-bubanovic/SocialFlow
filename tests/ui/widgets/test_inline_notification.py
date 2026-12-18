"""Tests for the reusable inline notification widget."""

import pytest

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.ui.icons import get_icon
from socialflow.ui.widgets import InlineNotificationWidget


def test_inline_notification_starts_empty(qtbot) -> None:
    widget = InlineNotificationWidget()
    qtbot.addWidget(widget)

    assert widget.text() == ""
    assert widget.property("status") == ""
    assert widget.isHidden()
    assert not widget._dismissal_timer.is_active


@pytest.mark.parametrize(
    ("severity", "icon_name", "foreground"),
    [
        (
            NotificationSeverity.SUCCESS,
            "status-success",
            "#166534",
        ),
        (
            NotificationSeverity.ERROR,
            "status-error",
            "#991b1b",
        ),
        (
            NotificationSeverity.WARNING,
            "status-warning",
            "#92400e",
        ),
        (
            NotificationSeverity.INFO,
            "info",
            "#1e40af",
        ),
        (
            NotificationSeverity.PROGRESS,
            "status-progress",
            "#374151",
        ),
    ],
)
def test_inline_notification_uses_shared_appearance(
    qtbot,
    severity,
    icon_name,
    foreground,
) -> None:
    widget = InlineNotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        severity,
        "Test notification",
    )

    size = QSize(18, 18)

    expected = get_icon(
        icon_name,
        color=QColor(foreground),
    ).pixmap(size)

    assert widget.text() == "Test notification"
    assert widget.property("status") == severity.value
    assert foreground in widget.styleSheet()
    assert not widget.isHidden()

    assert (
        widget.severity_icon.pixmap().toImage()
        == expected.toImage()
    )

    assert not widget.dismiss_button.icon().isNull()

    assert widget.dismiss_button.toolTip() == (
        "Dismiss notification"
    )

    assert widget._dismissal_timer.is_active == (
        severity is not NotificationSeverity.PROGRESS
    )


def test_inline_notification_uses_plain_wrapped_text(
    qtbot,
) -> None:
    widget = InlineNotificationWidget()
    qtbot.addWidget(widget)

    message = "<b>Text, not markup</b>"

    widget.show_notification(
        NotificationSeverity.INFO,
        message,
    )

    assert widget.text() == message

    assert (
        widget.message_label.textFormat()
        == Qt.TextFormat.PlainText
    )

    assert widget.message_label.wordWrap()


def test_inline_notification_manual_dismissal(
    qtbot,
) -> None:
    widget = InlineNotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        NotificationSeverity.SUCCESS,
        "Done",
    )

    widget.dismiss_button.click()

    assert widget.text() == ""
    assert widget.property("status") == ""
    assert widget.isHidden()
    assert not widget._dismissal_timer.is_active


def test_inline_notification_automatic_dismissal(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal."
        "get_notification_timeout_ms",
        lambda _severity: 25,
    )

    widget = InlineNotificationWidget()
    qtbot.addWidget(widget)

    with qtbot.waitSignal(
        widget._dismissal_timer.expired,
        timeout=1000,
    ):
        widget.show_notification(
            NotificationSeverity.SUCCESS,
            "Done",
        )

    assert widget.text() == ""
    assert widget.property("status") == ""
    assert widget.isHidden()
    assert not widget._dismissal_timer.is_active