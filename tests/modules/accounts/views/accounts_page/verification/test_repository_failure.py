from unittest.mock import Mock
import pytest


from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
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
from socialflow.application.notifications.notification import Notification
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)


from ..helpers import InMemoryAccountRepository


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
@pytest.mark.parametrize(
    "error_type",
    [AccountStorageError, OSError],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_verification_suppresses_outcome_on_repository_failure(
    qtbot,
    destination,
    error_type,
    signal_kind,
) -> None:
    """Verification must fail closed when account storage is unavailable."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=Mock(
            spec=ConnectionVerifier
        ),
        facebook_connection_verifier=Mock(
            spec=FacebookConnectionVerifier
        ),
        instagram_connection_verifier=Mock(
            spec=InstagramConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    account = Account(
        name="Verification account",
        destination=destination,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controllers = {
        PublishingDestination.WORDPRESS:
            page._verification_controller,
        PublishingDestination.FACEBOOK:
            page._facebook_verification_controller,
        PublishingDestination.INSTAGRAM:
            page._instagram_verification_controller,
    }

    controller = controllers[destination]
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)

    assert page._active_verification_account_id == account.id
    assert page._active_verification_destination == destination

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    completed = Mock()
    page.verification_finished.connect(completed)

    page.account_status.show_info("Existing account status.")

    previous_text = page.account_status.text()
    previous_status = page.account_status.property("status")

    # Simulate a repository failure after verification has started.
    repository.all = Mock(
        side_effect=error_type(
            "Sensitive repository failure details."
        )
    )

    if signal_kind == "worker_error":
        controller.error_occurred.emit(
            "Sensitive verification error details."
        )

    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="Sensitive verification result details.",
            )
        )

    repository.all.assert_called_once_with()

    # No outcome may be displayed without reliable account context.
    assert received == []
    assert page.account_status.text() == previous_text
    assert (
        page.account_status.property("status")
        == previous_status
    )

    # Repository failure must not prematurely complete verification.
    assert page._active_verification_account_id == account.id
    assert page._active_verification_destination == destination
    completed.assert_not_called()

    # Legitimate completion must remain possible.
    controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None
    completed.assert_called_once_with()

    # Duplicate completion must remain harmless.
    controller.finished.emit()

    completed.assert_called_once_with()
