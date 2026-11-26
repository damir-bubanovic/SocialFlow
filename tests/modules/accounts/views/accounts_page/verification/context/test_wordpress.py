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
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from ...helpers import InMemoryAccountRepository


@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_removed_wordpress_account_suppresses_verification_notification(
    qtbot,
    signal_kind,
) -> None:
    """Removed accounts must not produce verification notifications."""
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

    account = Account(
        name="Removed WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    received = []
    page.notification_requested.connect(received.append)

    repository.remove(account)

    if signal_kind == "worker_error":
        controller.error_occurred.emit("Sensitive worker error")
    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )
        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="Sensitive verification details",
            )
        )

    assert received == []


def test_wordpress_verification_notification_survives_selection_change(
    qtbot,
) -> None:
    """Verification must report the original account after selection changes."""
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

    first = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="Other WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(first)
    repository.add(second)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._verification_controller
    assert controller is not None

    controller.start = Mock()

    page._handle_verify_connection()

    assert page._active_verification_account_id == first.id

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_list.setCurrentRow(1)

    assert page.account_list.selected_account().id == second.id

    controller.result_ready.emit(
        ConnectionResult(
            status=ConnectionStatus.CONNECTED,
            message="Sensitive verification details",
        )
    )

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.SUCCESS
    assert received[0].title == "WordPress connection verified"
    assert received[0].source == "accounts"
    assert "Sensitive verification details" not in received[0].message


@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_converted_wordpress_account_suppresses_verification_notification(
    qtbot,
    signal_kind,
) -> None:
    """Converted accounts must not report old-platform verification."""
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

    original = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(original)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == original.id

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    converted = Account(
        name="Converted Facebook",
        destination=PublishingDestination.FACEBOOK,
        id=original.id,
    )
    repository.update(original, converted)

    assert repository.all()[0].id == original.id
    assert (
        repository.all()[0].destination
        == PublishingDestination.FACEBOOK
    )

    if signal_kind == "worker_error":
        controller.error_occurred.emit("Sensitive worker error")
    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )
        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="Sensitive verification details",
            )
        )

    assert received == []
