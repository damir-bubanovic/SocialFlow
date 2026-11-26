from unittest.mock import Mock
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
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)
from ...helpers import InMemoryAccountRepository


def test_verification_keeps_original_account_when_selection_changes(
    qtbot,
) -> None:
    """Changing selection must not replace the account being verified."""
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
        name="First WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="Second WordPress",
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

    assert controller.start.call_args.args[0].id == first.id

    page.account_list.setCurrentRow(1)

    assert page.account_list.selected_account().id == second.id
    assert page._active_verification_account_id == first.id


def test_verification_finished_clears_original_account_context(
    qtbot,
) -> None:
    """Finishing verification must clear the stored account identity."""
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
        name="WordPress account",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == account.id

    with qtbot.waitSignal(
        page.verification_finished,
        timeout=1000,
    ):
        controller.finished.emit()

    assert page._active_verification_account_id is None


def test_active_verification_account_remains_valid_after_selection_change(
    qtbot,
) -> None:
    """Changing selection must not invalidate the original account."""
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
        name="First WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    second = Account(
        name="Second WordPress",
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

    page.account_list.setCurrentRow(1)

    assert page._active_verification_account_id == first.id
    assert page._active_verification_account_exists()


def test_active_verification_account_invalid_after_removal(qtbot) -> None:
    """A removed account must invalidate its verification context."""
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
        name="WordPress account",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_exists()

    repository.remove(account)

    assert page._active_verification_account_id == account.id
    assert not page._active_verification_account_exists()


def test_instagram_verification_finished_clears_account_context(
    qtbot,
) -> None:
    """Instagram completion must clear the original verification account."""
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

    account = Account(
        name="Instagram account",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(account)
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    controller = page._instagram_verification_controller
    assert controller is not None

    controller.start = Mock()
    page._handle_verify_connection()

    assert page._active_verification_account_id == account.id

    with qtbot.waitSignal(page.verification_finished, timeout=1000):
        controller.finished.emit()

    assert page._active_verification_account_id is None
