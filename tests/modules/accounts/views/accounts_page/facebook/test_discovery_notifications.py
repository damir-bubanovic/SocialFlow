

from socialflow.core.destination import PublishingDestination
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)


from ..helpers import create_accounts_page, select_platform


def test_facebook_discovery_error_emits_notification(qtbot) -> None:
    """An active discovery error emits a structured notification."""
    from socialflow.application.notifications.notification import (
        Notification,
        NotificationSeverity,
    )

    page = create_accounts_page()
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.FACEBOOK)

    page._facebook_discovery_context = (
        page._current_facebook_discovery_context()
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    sensitive_error = (
        "Authentication failed: "
        "access_token=sensitive-user-token"
    )

    page._handle_facebook_discovery_error(sensitive_error)

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == "Facebook Page discovery failed"
    expected_message = (
        "Facebook Pages could not be retrieved. "
        "Check your access token and permissions, then try again."
    )

    assert notification.message == expected_message
    assert notification.source == "accounts"

    assert expected_message in page.account_status.text()
    assert page.account_status.property("status") == "error"

    assert "sensitive-user-token" not in notification.message
    assert "sensitive-user-token" not in page.account_status.text()
    assert sensitive_error not in notification.message
    assert sensitive_error not in page.account_status.text()


def test_stale_facebook_discovery_error_does_not_emit_notification(
    qtbot,
) -> None:
    """An invalidated discovery must not emit an application notification."""
    page = create_accounts_page()
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.FACEBOOK)

    page._facebook_discovery_context = (
        page._current_facebook_discovery_context()
    )

    received: list[object] = []
    page.notification_requested.connect(received.append)

    page._invalidate_facebook_discovery()

    page.account_status.show_info("Current account feedback.")

    previous_text = page.account_status.text()
    previous_status = page.account_status.property("status")

    page._handle_facebook_discovery_error(
        "Outdated Facebook discovery error: sensitive-user-token"
    )

    assert received == []
    assert page.account_status.text() == previous_text
    assert page.account_status.property("status") == previous_status


def test_facebook_discovery_success_emits_notification(qtbot) -> None:
    """Valid discovery results emit a success notification."""
    from socialflow.application.notifications.notification import (
        Notification,
        NotificationSeverity,
    )

    page = create_accounts_page()
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.FACEBOOK)

    page._facebook_discovery_context = (
        page._current_facebook_discovery_context()
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page._handle_facebook_pages_discovered([])

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.SUCCESS
    assert received[0].title == "Facebook Page discovery complete"
    assert received[0].message == "Found 0 Facebook Pages."
    assert received[0].source == "accounts"


def test_stale_facebook_discovery_success_does_not_emit_notification(
    qtbot,
) -> None:
    """Invalidated discovery results must not produce success."""
    page = create_accounts_page()
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.FACEBOOK)

    page._facebook_discovery_context = (
        page._current_facebook_discovery_context()
    )

    received: list[object] = []
    page.notification_requested.connect(received.append)

    page._invalidate_facebook_discovery()

    page._handle_facebook_pages_discovered([])

    assert received == []
