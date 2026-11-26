from unittest.mock import Mock
import pytest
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
from ...helpers import InMemoryAccountRepository


@pytest.mark.parametrize(
    "context_change",
    ["removed", "converted", "selection_changed"],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_facebook_verification_notification_context(
    qtbot,
    context_change,
    signal_kind,
) -> None:
    """Facebook notifications must respect the original account context."""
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

    original = Account(
        name="Original Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    other = Account(
        name="Other WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(original)
    repository.add(other)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._facebook_verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(original)
    assert page._active_verification_account_id == original.id

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    if context_change == "removed":
        repository.remove(original)

    elif context_change == "converted":
        converted = Account(
            name="Converted WordPress",
            destination=PublishingDestination.WORDPRESS,
            id=original.id,
        )
        repository.update(original, converted)

    else:
        page.account_list.setCurrentRow(1)
        assert page.account_list.selected_account() == other

    if signal_kind == "worker_error":
        controller.error_occurred.emit(
            "secret-facebook-token-123"
        )
        expected_severity = NotificationSeverity.ERROR
        expected_title = "Facebook verification error"

    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="secret-facebook-token-123",
            )
        )

        expected_severity = (
            NotificationSeverity.SUCCESS
            if signal_kind == "success"
            else NotificationSeverity.ERROR
        )

        expected_title = (
            "Facebook connection verified"
            if signal_kind == "success"
            else "Facebook verification failed"
        )

    if context_change == "selection_changed":
        assert len(received) == 1
        assert received[0].severity == expected_severity
        assert received[0].title == expected_title
        assert received[0].source == "accounts"
        assert "secret-facebook-token-123" not in received[0].message
        assert received[0].technical_details is None
    else:
        assert received == []


@pytest.mark.parametrize(
    "context_change",
    ["removed", "converted", "selection_changed"],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_instagram_verification_notification_context(
    qtbot,
    context_change,
    signal_kind,
) -> None:
    """Instagram notifications must respect the original account context."""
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

    original = Account(
        name="Original Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )
    other = Account(
        name="Other WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(original)
    repository.add(other)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._instagram_verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(original)
    assert page._active_verification_account_id == original.id

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    if context_change == "removed":
        repository.remove(original)

    elif context_change == "converted":
        converted = Account(
            name="Converted WordPress",
            destination=PublishingDestination.WORDPRESS,
            id=original.id,
        )
        repository.update(original, converted)

    else:
        page.account_list.setCurrentRow(1)
        assert page.account_list.selected_account() == other

    if signal_kind == "worker_error":
        controller.error_occurred.emit(
            "secret-instagram-token-123"
        )
        expected_severity = NotificationSeverity.ERROR
        expected_title = "Instagram verification error"

    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="secret-instagram-token-123",
            )
        )

        expected_severity = (
            NotificationSeverity.SUCCESS
            if signal_kind == "success"
            else NotificationSeverity.ERROR
        )

        expected_title = (
            "Instagram connection verified"
            if signal_kind == "success"
            else "Instagram verification failed"
        )

    if context_change == "selection_changed":
        assert len(received) == 1
        assert received[0].severity == expected_severity
        assert received[0].title == expected_title
        assert received[0].source == "accounts"
        assert "secret-instagram-token-123" not in received[0].message
        assert received[0].technical_details is None
    else:
        assert received == []
