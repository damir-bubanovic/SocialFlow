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
from socialflow.application.notifications.notification import Notification
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)


from ..helpers import InMemoryAccountRepository


@pytest.mark.parametrize(
    "original_destination, converted_destination",
    [
        (
            PublishingDestination.WORDPRESS,
            PublishingDestination.FACEBOOK,
        ),
        (
            PublishingDestination.WORDPRESS,
            PublishingDestination.INSTAGRAM,
        ),
        (
            PublishingDestination.FACEBOOK,
            PublishingDestination.WORDPRESS,
        ),
        (
            PublishingDestination.FACEBOOK,
            PublishingDestination.INSTAGRAM,
        ),
        (
            PublishingDestination.INSTAGRAM,
            PublishingDestination.WORDPRESS,
        ),
        (
            PublishingDestination.INSTAGRAM,
            PublishingDestination.FACEBOOK,
        ),
    ],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_verification_rejects_wrong_provider_after_conversion(
    qtbot,
    original_destination,
    converted_destination,
    signal_kind,
) -> None:
    """Account conversion must not authorize another verification provider."""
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

    original = Account(
        name="Original account",
        destination=original_destination,
    )
    repository.add(original)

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

    original_controller = controllers[original_destination]
    wrong_controller = controllers[converted_destination]

    assert original_controller is not None
    assert wrong_controller is not None

    original_controller.start = Mock()
    wrong_controller.start = Mock()

    page._handle_verify_connection()

    original_controller.start.assert_called_once_with(original)
    wrong_controller.start.assert_not_called()

    assert page._active_verification_account_id == original.id

    converted = Account(
        name="Converted account",
        destination=converted_destination,
        id=original.id,
    )
    repository.update(original, converted)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    if signal_kind == "worker_error":
        wrong_controller.error_occurred.emit(
            "secret-verification-token-123"
        )
    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        wrong_controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message="secret-verification-token-123",
            )
        )

    assert received == []

@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_verification_destination_context_lifecycle(
    qtbot,
    destination,
) -> None:
    """Every provider must capture and clear its destination context."""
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

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None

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
    assert page._active_verification_account_exists(destination)

    for other_destination in controllers:
        if other_destination != destination:
            assert not page._active_verification_account_exists(
                other_destination
            )

    with qtbot.waitSignal(page.verification_finished, timeout=1000):
        controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None
    assert not page._active_verification_account_exists()
    assert not page._active_verification_account_exists(destination)

@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
@pytest.mark.parametrize(
    "account_state",
    ["unchanged", "removed", "converted"],
)
def test_verification_ignores_wrong_provider_completion(
    qtbot,
    destination,
    account_state,
) -> None:
    """Only the originating provider may complete verification."""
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

    active_controller = controllers[destination]
    assert active_controller is not None

    active_controller.start = Mock()
    page._handle_verify_connection()

    active_controller.start.assert_called_once_with(account)

    completed = Mock()
    page.verification_finished.connect(completed)

    if account_state == "removed":
        repository.remove(account)

    elif account_state == "converted":
        converted_destination = next(
            other_destination
            for other_destination in controllers
            if other_destination != destination
        )

        converted = Account(
            name="Converted account",
            destination=converted_destination,
            id=account.id,
        )
        repository.update(account, converted)

    for other_destination, controller in controllers.items():
        if other_destination == destination:
            continue

        assert controller is not None
        controller.finished.emit()

        assert page._active_verification_account_id == account.id
        assert page._active_verification_destination == destination
        completed.assert_not_called()

    active_controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None
    completed.assert_called_once_with()

    # Duplicate completion must not emit another completion signal.
    active_controller.finished.emit()

    completed.assert_called_once_with()

def test_verification_finished_signal_emitted_once(qtbot) -> None:
    """Only an active verification may emit one page completion signal."""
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

    received: list[bool] = []
    page.verification_finished.connect(lambda: received.append(True))

    controller = page._verification_controller
    assert controller is not None

    # Completion without an active verification must be ignored.
    controller.finished.emit()

    assert received == []

    account = Account(
        name="WordPress verification account",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller.start = Mock()
    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)

    assert page._active_verification_account_id == account.id
    assert (
        page._active_verification_destination
        == PublishingDestination.WORDPRESS
    )

    # Legitimate completion must emit exactly one page signal.
    controller.finished.emit()

    assert received == [True]
    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None

    # Duplicate completion must be ignored.
    controller.finished.emit()

    assert received == [True]
