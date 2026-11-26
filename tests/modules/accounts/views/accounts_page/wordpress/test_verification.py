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
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.models.connection_status import ConnectionStatus
from socialflow.modules.accounts.models.wordpress_connection_config import (
    WordPressConnectionConfig,
)


from ..helpers import InMemoryAccountRepository, create_accounts_page


def test_accounts_page_accepts_wordpress_verifier(qtbot) -> None:
    verifier = Mock(spec=ConnectionVerifier)

    page = create_accounts_page()
    qtbot.addWidget(page)

    # Existing pages must remain usable without a verifier.
    assert page._wordpress_connection_verifier is None

    repository = InMemoryAccountRepository()

    page_with_verifier = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page_with_verifier)

    assert page_with_verifier._wordpress_connection_verifier is verifier


def test_verify_button_only_enabled_for_wordpress_account(qtbot) -> None:
    """Verification is available only for selected WordPress accounts."""
    repository = InMemoryAccountRepository()
    repository.add(
        Account(
            name="Facebook",
            destination=PublishingDestination.FACEBOOK,
        )
    )
    repository.add(
        Account(
            name="WordPress",
            destination=PublishingDestination.WORDPRESS,
        )
    )

    verifier = Mock(spec=ConnectionVerifier)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    assert not page.verify_button.isEnabled()

    page.account_list.setCurrentRow(0)
    assert not page.verify_button.isEnabled()

    page.account_list.setCurrentRow(1)
    assert page.verify_button.isEnabled()

    page.account_list.clearSelection()
    page.account_list.setCurrentRow(-1)
    page._update_account_buttons()

    assert page.account_list.selected_account() is None
    assert not page.verify_button.isEnabled()


def test_accounts_page_verifies_selected_wordpress_account(qtbot) -> None:
    """Verification uses the selected account's saved configuration."""
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )
    repository.add(account)

    verifier = Mock(spec=ConnectionVerifier)
    verifier.verify.return_value = ConnectionResult(
        status=ConnectionStatus.CONNECTED,
        message="WordPress connection verified successfully.",
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    assert page.verify_button.isEnabled()

    controller = page._verification_controller
    assert controller is not None

    with qtbot.waitSignal(controller.finished, timeout=3000):
        page.verify_button.click()

    assert not controller.is_running

    verifier.verify.assert_called_once_with(account)
    assert (
            page.account_status.text()
            == "The WordPress account connection is working."
    )
    assert page.account_status.property("status") == "success"


def test_accounts_page_displays_failed_wordpress_verification(qtbot) -> None:
    """Failed WordPress verification displays an error message."""
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
        wordpress_config=WordPressConnectionConfig(
            site_url="https://example.com",
            username="admin",
        ),
    )
    repository.add(account)

    verifier = Mock(spec=ConnectionVerifier)
    verifier.verify.return_value = ConnectionResult(
        status=ConnectionStatus.INVALID_CREDENTIALS,
        message="WordPress authentication was rejected.",
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)
    controller = page._verification_controller
    assert controller is not None

    with qtbot.waitSignal(controller.finished, timeout=3000):
        page.verify_button.click()

    assert not controller.is_running

    verifier.verify.assert_called_once_with(account)
    assert (
            page.account_status.text()
            == "The WordPress account connection could not be verified."
    )
    assert page.account_status.property("status") == "error"


def test_accounts_page_handles_credential_failure_during_verification(
    qtbot,
) -> None:
    """Credential storage errors must not crash connection verification."""
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    verifier = Mock(spec=ConnectionVerifier)
    verifier.verify.side_effect = CredentialStorageError(
        "Could not access stored credentials."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    assert page.verify_button.isEnabled()

    controller = page._verification_controller
    assert controller is not None

    with qtbot.waitSignal(controller.finished, timeout=3000):
        page.verify_button.click()

    assert not controller.is_running

    verifier.verify.assert_called_once_with(account)

    assert (
            page.account_status.text()
            == (
                "An unexpected error occurred while verifying "
                "the WordPress account connection."
            )
    )
    assert page.account_status.property("status") == "error"


def test_accounts_page_closes_during_active_wordpress_verification(
    qtbot,
) -> None:
    """Closing the page waits for active WordPress verification."""
    from threading import Event, Thread

    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    started = Event()
    release = Event()

    verifier = Mock(spec=ConnectionVerifier)

    def verify(_account):
        started.set()
        if not release.wait(timeout=3):
            raise TimeoutError("Test worker was not released.")

        return ConnectionResult(
            status=ConnectionStatus.CONNECTED,
            message="WordPress connection verified.",
        )

    verifier.verify.side_effect = verify

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=verifier,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)
    page.verify_button.click()

    assert started.wait(timeout=2)
    assert page._verification_controller.is_running

    releaser = Thread(target=lambda: release.set())
    releaser.start()

    try:
        page.close()
    finally:
        release.set()
        releaser.join(timeout=2)

    qtbot.waitUntil(
        lambda: not page._verification_controller.is_running,
        timeout=3000,
    )

    verifier.verify.assert_called_once_with(account)
