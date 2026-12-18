"""MainWindow notifications tests."""

from unittest.mock import (
    patch,
)
from socialflow.ui.main_window import MainWindow
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.application.notifications.notification_manager import (
    NotificationManager,
)
from socialflow.ui.notification_bridge import NotificationBridge
from socialflow.ui.notification_widget import NotificationWidget


def test_main_window_initializes_notification_infrastructure(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    assert isinstance(window.notification_manager, NotificationManager)
    assert isinstance(window.notification_bridge, NotificationBridge)
    assert isinstance(window.notification_widget, NotificationWidget)

    assert window.centralWidget() is window.main_content


def test_main_window_displays_published_notification(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.SUCCESS,
        title="Facebook Page connected",
        message="Connection verified successfully.",
        source="facebook",
    )

    window.notification_manager.publish(notification)

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    assert window.notification_widget.title_label.text() == (
        "Facebook Page connected"
    )
    assert window.notification_widget.message_label.text() == (
        "Connection verified successfully."
    )


def test_main_window_notification_widget_starts_empty(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.notification_widget.notification is None
    assert window.notification_widget.isHidden()


def test_main_window_closes_notification_bridge(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    with patch.object(
        window.notification_bridge,
        "close",
        wraps=window.notification_bridge.close,
    ) as bridge_close:
        assert window.close()

    bridge_close.assert_called_once_with()


def test_main_window_receives_notification_from_background_thread(
    qtbot,
) -> None:
    """Worker notifications must reach the main window safely."""
    from threading import Thread, get_ident

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.SUCCESS,
        title="Background publishing complete",
        message="The operation finished successfully.",
        source="facebook",
    )

    gui_thread_id = get_ident()
    worker_thread_ids: list[int] = []

    def publish_from_worker() -> None:
        worker_thread_ids.append(get_ident())
        window.notification_manager.publish(notification)

    worker = Thread(target=publish_from_worker)
    worker.start()
    worker.join(timeout=5)

    assert not worker.is_alive()
    assert worker_thread_ids
    assert worker_thread_ids[0] != gui_thread_id

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    assert window.notification_widget.title_label.text() == (
        "Background publishing complete"
    )
    assert window.notification_widget.message_label.text() == (
        "The operation finished successfully."
    )


def test_main_window_dismissal_preserves_notification_history(
    qtbot,
) -> None:
    """Dismissing a message must not erase notification history."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.WARNING,
        title="Account needs attention",
        message="Please verify your connection.",
        source="wordpress",
    )

    window.notification_manager.publish(notification)

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    window.notification_widget.dismiss_button.click()

    assert window.notification_widget.notification is None
    assert window.notification_widget.isHidden()
    assert window.notification_manager.history == (notification,)


def test_main_window_does_not_deliver_after_bridge_close(
    qtbot,
) -> None:
    """Closed notification bridges must ignore later notifications."""
    window = MainWindow()
    qtbot.addWidget(window)

    window.notification_bridge.close()

    notification = Notification(
        severity=NotificationSeverity.INFO,
        title="Late notification",
        message="This should not be displayed.",
        source="instagram",
    )

    window.notification_manager.publish(notification)

    qtbot.wait(20)

    assert window.notification_widget.notification is None
    assert window.notification_manager.history == (notification,)


def test_main_window_receives_accounts_notification(qtbot) -> None:
    """Accounts notifications reach the shared manager and widget."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.ERROR,
        title="Facebook Page discovery failed",
        message="Unable to retrieve Facebook Pages.",
        source="accounts",
    )

    window.main_content.accounts_page.notification_requested.emit(
        notification
    )

    assert window.notification_manager.history == (notification,)

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    assert window.notification_widget.title_label.text() == (
        "Facebook Page discovery failed"
    )
    assert window.notification_widget.message_label.text() == (
        "Unable to retrieve Facebook Pages."
    )


def test_main_window_accounts_notification_preserves_history_after_dismissal(
    qtbot,
) -> None:
    """Dismissing an Accounts notification must preserve its history."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.WARNING,
        title="Account requires attention",
        message="Please verify the account connection.",
        source="accounts",
    )

    window.main_content.accounts_page.notification_requested.emit(
        notification
    )

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    window.notification_widget.dismiss_button.click()

    assert window.notification_widget.notification is None
    assert window.notification_widget.isHidden()
    assert window.notification_manager.history == (notification,)


def test_main_window_receives_publishing_notification(qtbot) -> None:
    """Publishing notifications reach the shared manager and widget."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    notification = Notification(
        severity=NotificationSeverity.ERROR,
        title="Publishing failed",
        message="Published successfully to 0 of 1 accounts.",
        source="publishing",
    )

    window.main_content.posts_page.notification_requested.emit(
        notification
    )

    assert window.notification_manager.history == (notification,)

    qtbot.waitUntil(
        lambda: window.notification_widget.notification is notification,
        timeout=3000,
    )

    assert window.notification_widget.title_label.text() == (
        "Publishing failed"
    )
    assert window.notification_widget.message_label.text() == (
        "Published successfully to 0 of 1 accounts."
    )

def test_automatic_dismissal_preserves_notification_history(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal.get_notification_timeout_ms",
        lambda _severity: 25,
    )

    window = MainWindow()
    qtbot.addWidget(window)

    notification = Notification(
        severity=NotificationSeverity.SUCCESS,
        title="Connection verified",
        message="The account connection is working.",
        source="accounts",
    )

    with qtbot.waitSignal(
        window.notification_widget._dismissal_timer.expired,
        timeout=3000,
    ):
        window.notification_manager.publish(notification)

    assert window.notification_widget.notification is None
    assert window.notification_widget.isHidden()
    assert window.notification_manager.history == (notification,)