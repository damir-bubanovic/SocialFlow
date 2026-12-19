from unittest.mock import Mock
import pytest


from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.models.connection_status import ConnectionStatus
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)


from ..helpers import InMemoryAccountRepository


def test_wordpress_verification_success_emits_safe_notification(qtbot) -> None:
    """Successful verification publishes a credential-safe notification."""
    from socialflow.application.notifications.notification import (
        Notification,
        NotificationSeverity,
    )

    repository = InMemoryAccountRepository()
    verifier = Mock(spec=ConnectionVerifier)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._verification_controller
    assert controller is not None

    account = Account(
        name="WordPress success",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == account.id

    controller.result_ready.emit(
        ConnectionResult(
            status=ConnectionStatus.CONNECTED,
            message="Private verification details",
        )
    )

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.SUCCESS
    assert received[0].title == "WordPress connection verified"
    assert received[0].source == "accounts"
    assert "Private verification details" not in received[0].message


def test_wordpress_verification_failure_emits_safe_notification(qtbot) -> None:
    """Failed verification must not expose provider error details."""
    from socialflow.application.notifications.notification import (
        Notification,
        NotificationSeverity,
    )

    repository = InMemoryAccountRepository()
    verifier = Mock(spec=ConnectionVerifier)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._verification_controller
    assert controller is not None

    account = Account(
        name="WordPress failure",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == account.id

    controller.result_ready.emit(
        ConnectionResult(
            status=ConnectionStatus.INVALID_CREDENTIALS,
            message="Sensitive authentication details",
        )
    )

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.ERROR
    assert received[0].title == "WordPress verification failed"
    assert received[0].source == "accounts"
    assert "Sensitive authentication details" not in received[0].message

def test_wordpress_verification_worker_error_emits_safe_notification(
    qtbot,
) -> None:
    """Worker errors must not expose sensitive details in notifications."""
    from socialflow.application.notifications.notification import (
        Notification,
        NotificationSeverity,
    )

    repository = InMemoryAccountRepository()
    verifier = Mock(spec=ConnectionVerifier)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._verification_controller
    assert controller is not None

    account = Account(
        name="WordPress worker error",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == account.id

    sensitive_error = "Verification failed: secret-token-123"

    controller.error_occurred.emit(sensitive_error)

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == "WordPress verification error"
    assert notification.source == "accounts"

    assert sensitive_error not in notification.message
    assert "secret-token-123" not in notification.message
    assert notification.technical_details is None

@pytest.mark.parametrize(
    ("status", "expected_severity", "expected_title"),
    [
        (
            ConnectionStatus.CONNECTED,
            NotificationSeverity.SUCCESS,
            "Facebook connection verified",
        ),
        (
            ConnectionStatus.INVALID_CREDENTIALS,
            NotificationSeverity.ERROR,
            "Facebook verification failed",
        ),
    ],
)
def test_facebook_verification_result_emits_safe_notification(
    qtbot,
    status,
    expected_severity,
    expected_title,
) -> None:
    """Facebook verification results must produce safe notifications."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        facebook_connection_verifier=Mock(
            spec=FacebookConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._facebook_verification_controller
    assert controller is not None

    account = Account(
        name="Facebook account",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)
    assert page._active_verification_account_id == account.id

    controller.result_ready.emit(
        ConnectionResult(
            status=status,
            message="secret-facebook-token-123",
        )
    )

    assert len(received) == 1
    assert received[0].severity == expected_severity
    assert received[0].title == expected_title
    assert received[0].source == "accounts"
    assert "secret-facebook-token-123" not in received[0].message
    assert received[0].technical_details is None

    if status is ConnectionStatus.INVALID_CREDENTIALS:
        assert "expired or invalid" in received[0].message
        assert "fresh user access token" in received[0].message


def test_facebook_verification_worker_error_emits_safe_notification(
    qtbot,
) -> None:
    """Facebook worker errors must not leak sensitive information."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        facebook_connection_verifier=Mock(
            spec=FacebookConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._facebook_verification_controller
    assert controller is not None

    account = Account(
        name="Facebook account",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)
    assert page._active_verification_account_id == account.id

    controller.error_occurred.emit(
        "Facebook Graph API error: secret-facebook-token-123"
    )

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.ERROR
    assert received[0].title == "Facebook verification error"
    assert received[0].source == "accounts"
    assert "secret-facebook-token-123" not in received[0].message
    assert received[0].technical_details is None

@pytest.mark.parametrize(
    ("status", "expected_severity", "expected_title"),
    [
        (
            ConnectionStatus.CONNECTED,
            NotificationSeverity.SUCCESS,
            "Instagram connection verified",
        ),
        (
            ConnectionStatus.INVALID_CREDENTIALS,
            NotificationSeverity.ERROR,
            "Instagram verification failed",
        ),
    ],
)
def test_instagram_verification_result_emits_safe_notification(
    qtbot,
    status,
    expected_severity,
    expected_title,
) -> None:
    """Instagram verification results emit credential-safe notifications."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        instagram_connection_verifier=Mock(
            spec=InstagramConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._instagram_verification_controller
    assert controller is not None

    account = Account(
        name="Instagram account",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)
    assert page._active_verification_account_id == account.id

    controller.result_ready.emit(
        ConnectionResult(
            status=status,
            message="secret-instagram-token-123",
        )
    )

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == expected_severity
    assert notification.title == expected_title
    assert notification.source == "accounts"
    assert "secret-instagram-token-123" not in notification.message
    assert notification.technical_details is None

    if status is ConnectionStatus.INVALID_CREDENTIALS:
        assert notification.message == (
            "Instagram access token is missing, expired or invalid, "
            "or the required permissions are unavailable. "
            "In Accounts, enter a valid Instagram access token "
            "obtained through Facebook Login, save changes "
            "and verify again."
        )


def test_instagram_verification_worker_error_emits_safe_notification(
    qtbot,
) -> None:
    """Instagram worker errors must not leak sensitive information."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        instagram_connection_verifier=Mock(
            spec=InstagramConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    controller = page._instagram_verification_controller
    assert controller is not None

    account = Account(
        name="Instagram account",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)
    assert page._active_verification_account_id == account.id

    controller.error_occurred.emit(
        "Instagram Graph API error: secret-instagram-token-123"
    )

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == "Instagram verification error"
    assert notification.source == "accounts"
    assert "secret-instagram-token-123" not in notification.message
    assert notification.technical_details is None
