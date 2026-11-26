import pytest

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)


@pytest.mark.parametrize(
    "severity",
    list(NotificationSeverity),
)
def test_notification_supports_all_severities(
    severity: NotificationSeverity,
) -> None:
    notification = Notification(
        severity=severity,
        title="Operation result",
        message="Operation completed.",
        source="accounts",
    )

    assert notification.severity is severity
    assert notification.title == "Operation result"
    assert notification.message == "Operation completed."
    assert notification.source == "accounts"
    assert notification.technical_details is None


def test_notification_supports_technical_details() -> None:
    notification = Notification(
        severity=NotificationSeverity.ERROR,
        title="Facebook connection failed",
        message="Your access token has expired.",
        source="facebook",
        technical_details="HTTP 401, code 190, subcode 463",
    )

    assert notification.technical_details == (
        "HTTP 401, code 190, subcode 463"
    )


@pytest.mark.parametrize(
    ("field_name", "invalid_value"),
    [
        ("title", ""),
        ("title", "   "),
        ("message", ""),
        ("message", "   "),
        ("source", ""),
        ("source", "   "),
    ],
)
def test_notification_rejects_empty_required_fields(
    field_name: str,
    invalid_value: str,
) -> None:
    values = dict(
        severity=NotificationSeverity.ERROR,
        title="Error",
        message="Something failed.",
        source="accounts",
    )
    values[field_name] = invalid_value

    with pytest.raises(ValueError):
        Notification(**values)


def test_notification_rejects_invalid_severity() -> None:
    from typing import cast

    with pytest.raises(ValueError):
        Notification(
            severity=cast(NotificationSeverity, "invalid"),
            title="Invalid",
            message="Invalid severity.",
            source="accounts",
        )


def test_notification_is_immutable() -> None:
    from dataclasses import FrozenInstanceError

    notification = Notification(
        severity=NotificationSeverity.SUCCESS,
        title="Account saved",
        message="Account saved successfully.",
        source="accounts",
    )

    with pytest.raises(FrozenInstanceError):
        setattr(notification, "title", "Changed")