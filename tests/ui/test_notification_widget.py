import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor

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
    ("severity", "foreground"),
    (
        (NotificationSeverity.SUCCESS, "#166534"),
        (NotificationSeverity.ERROR, "#991b1b"),
        (NotificationSeverity.WARNING, "#92400e"),
        (NotificationSeverity.INFO, "#1e40af"),
        (NotificationSeverity.PROGRESS, "#374151"),
    ),
)
def test_dismiss_button_uses_expected_icon(
    qtbot,
    severity: NotificationSeverity,
    foreground: str,
) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification(severity))

    button = widget.dismiss_button
    expected_size = QSize(18, 18)
    expected_icon = get_icon(
        "close",
        color=QColor(foreground),
    )

    assert button.text() == "Dismiss"
    assert button.iconSize() == expected_size
    assert not button.icon().isNull()
    assert (
        button.icon().pixmap(expected_size).toImage()
        == expected_icon.pixmap(expected_size).toImage()
    )

def test_dismiss_icon_updates_when_severity_changes(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    size = QSize(18, 18)

    widget.show_notification(
        make_notification(NotificationSeverity.SUCCESS)
    )
    success_image = widget.dismiss_button.icon().pixmap(size).toImage()

    widget.show_notification(
        make_notification(NotificationSeverity.ERROR)
    )
    error_image = widget.dismiss_button.icon().pixmap(size).toImage()

    assert success_image != error_image
    assert (
        error_image
        == get_icon(
            "close",
            color=QColor("#991b1b"),
        ).pixmap(size).toImage()
    )


def test_clear_notification_restores_default_icon(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        make_notification(NotificationSeverity.ERROR)
    )
    widget.clear_notification()

    size = QSize(18, 18)

    assert widget.notification is None
    assert widget.isHidden()
    assert (
        widget.dismiss_button.icon().pixmap(size).toImage()
        == get_icon("close").pixmap(size).toImage()
    )

@pytest.mark.parametrize(
    ("severity", "icon_name", "foreground"),
    [
        (NotificationSeverity.SUCCESS, "status-success", "#166534"),
        (NotificationSeverity.ERROR, "status-error", "#991b1b"),
        (NotificationSeverity.WARNING, "status-warning", "#92400e"),
        (NotificationSeverity.INFO, "info", "#1e40af"),
        (NotificationSeverity.PROGRESS, "status-progress", "#374151"),
    ],
)
def test_notification_displays_severity_icon(
    qtbot,
    severity: NotificationSeverity,
    icon_name: str,
    foreground: str,
) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification(severity))

    size = QSize(20, 20)
    expected = get_icon(
        icon_name,
        color=QColor(foreground),
    ).pixmap(size)

    actual = widget.severity_icon.pixmap()

    assert widget.severity_icon.size() == size
    assert actual is not None
    assert not actual.isNull()
    assert actual.toImage() == expected.toImage()

    assert (
        widget.severity_icon.accessibleName()
        == f"{severity.value.capitalize()} notification"
    )


def test_severity_icon_updates_when_notification_changes(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        make_notification(NotificationSeverity.SUCCESS)
    )
    success_image = widget.severity_icon.pixmap().toImage()

    widget.show_notification(
        make_notification(NotificationSeverity.ERROR)
    )
    error_image = widget.severity_icon.pixmap().toImage()

    assert success_image != error_image


def test_clear_notification_removes_severity_icon(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(make_notification())
    widget.clear_notification()

    pixmap = widget.severity_icon.pixmap()

    assert pixmap is None or pixmap.isNull()
    assert widget.severity_icon.accessibleName() == ""
    assert widget.isHidden()

def test_widget_dismisses_notification_automatically(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda _severity: 25,
    )

    widget = NotificationWidget()
    qtbot.addWidget(widget)

    with qtbot.waitSignal(
        widget._dismissal_timer.expired,
        timeout=1000,
    ):
        widget.show_notification(
            make_notification(NotificationSeverity.SUCCESS)
        )

    assert widget.notification is None
    assert widget.isHidden()
    assert not widget._dismissal_timer.is_active


def test_manual_dismissal_stops_timer(qtbot) -> None:
    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        make_notification(NotificationSeverity.ERROR)
    )

    assert widget._dismissal_timer.is_active

    widget.dismiss_button.click()

    assert widget.notification is None
    assert not widget._dismissal_timer.is_active


def test_progress_replaces_timed_notification(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda severity: (
            None if severity is NotificationSeverity.PROGRESS else 25
        ),
    )

    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        make_notification(NotificationSeverity.SUCCESS)
    )

    progress = make_notification(NotificationSeverity.PROGRESS)
    widget.show_notification(progress)

    qtbot.wait(75)

    assert widget.notification is progress
    assert not widget.isHidden()
    assert not widget._dismissal_timer.is_active


def test_replacement_notification_gets_new_timeout(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda severity: (
            25 if severity is NotificationSeverity.SUCCESS else 10_000
        ),
    )

    widget = NotificationWidget()
    qtbot.addWidget(widget)

    widget.show_notification(
        make_notification(NotificationSeverity.SUCCESS)
    )

    replacement = make_notification(NotificationSeverity.WARNING)
    widget.show_notification(replacement)

    qtbot.wait(75)

    assert widget.notification is replacement
    assert widget._dismissal_timer.is_active

    widget.clear_notification()