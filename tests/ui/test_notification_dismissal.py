"""Tests for the shared notification dismissal timer and policy."""

from unittest.mock import Mock

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.ui.notification_dismissal import (
    NotificationDismissalTimer,
    get_notification_timeout_ms,
)


@pytest.mark.parametrize(
    ("severity", "timeout_ms"),
    [
        (NotificationSeverity.SUCCESS, 10_000),
        (NotificationSeverity.INFO, 10_000),
        (NotificationSeverity.WARNING, 20_000),
        (NotificationSeverity.ERROR, 20_000),
        (NotificationSeverity.PROGRESS, None),
    ],
)
def test_notification_timeout_policy(severity, timeout_ms) -> None:
    assert get_notification_timeout_ms(severity) == timeout_ms


def test_timer_emits_once(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda _severity: 25,
    )

    timer = NotificationDismissalTimer()
    listener = Mock()
    timer.expired.connect(listener)

    with qtbot.waitSignal(timer.expired, timeout=1000):
        timer.restart(NotificationSeverity.SUCCESS)
        assert timer.is_active

    assert not timer.is_active

    qtbot.wait(75)

    listener.assert_called_once_with()


def test_stopping_timer_prevents_expiry(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda _severity: 25,
    )

    timer = NotificationDismissalTimer()
    listener = Mock()
    timer.expired.connect(listener)

    timer.restart(NotificationSeverity.ERROR)
    timer.stop()

    qtbot.wait(75)

    assert not timer.is_active
    listener.assert_not_called()


def test_restart_replaces_old_timeout(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda severity: (
            25 if severity is NotificationSeverity.SUCCESS else 10_000
        ),
    )

    timer = NotificationDismissalTimer()
    listener = Mock()
    timer.expired.connect(listener)

    timer.restart(NotificationSeverity.SUCCESS)
    timer.restart(NotificationSeverity.WARNING)

    qtbot.wait(75)

    assert timer.is_active
    listener.assert_not_called()

    timer.stop()


def test_progress_cancels_pending_timeout(qtbot, monkeypatch) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda severity: (
            None if severity is NotificationSeverity.PROGRESS else 25
        ),
    )

    timer = NotificationDismissalTimer()
    listener = Mock()
    timer.expired.connect(listener)

    timer.restart(NotificationSeverity.INFO)
    timer.restart(NotificationSeverity.PROGRESS)

    qtbot.wait(75)

    assert not timer.is_active
    listener.assert_not_called()