from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)

from unittest.mock import Mock


from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.delete_wordpress_credentials import (
    DeleteWordPressCredentials,
)
from socialflow.modules.accounts.services.errors import (
    AccountCredentialCleanupIncompleteError,
)


from .helpers import InMemoryAccountRepository


def test_accounts_page_uses_cleanup_coordinator_without_duplicate_deletion(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    coordinator = Mock()
    coordinator.execute.side_effect = lambda selected: repository.remove(
        selected
    )

    legacy_delete = Mock(spec=DeleteWordPressCredentials)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=legacy_delete,
        remove_account_with_credential_cleanup=coordinator,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    with qtbot.waitSignal(page.accounts_changed):
        page.remove_button.click()

    coordinator.execute.assert_called_once_with(account)
    legacy_delete.execute.assert_not_called()

    assert repository.all() == ()
    assert page.account_list.count() == 0
    assert page.account_status.property("status") == "success"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.SUCCESS
    assert notification.title == 'Account removed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_refreshes_after_incomplete_credential_cleanup(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    coordinator = Mock()

    def remove_then_fail(selected: Account) -> None:
        repository.remove(selected)
        raise AccountCredentialCleanupIncompleteError(
            "Account removed, but credential cleanup is incomplete."
        )

    coordinator.execute.side_effect = remove_then_fail

    legacy_delete = Mock(spec=DeleteWordPressCredentials)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=legacy_delete,
        remove_account_with_credential_cleanup=coordinator,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    with qtbot.waitSignal(page.accounts_changed):
        page.remove_button.click()

    coordinator.execute.assert_called_once_with(account)
    legacy_delete.execute.assert_not_called()

    assert repository.all() == ()
    assert page.account_list.count() == 0
    assert page.account_list.selected_account() is None
    assert page.account_form.name_input.text() == ""
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.WARNING
    assert notification.title == 'Account removed with cleanup warning'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_preserves_account_when_cleanup_journal_fails(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    coordinator = Mock()
    coordinator.execute.side_effect = OSError(
        "Simulated cleanup journal write failure"
    )

    legacy_delete = Mock(spec=DeleteWordPressCredentials)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=legacy_delete,
        remove_account_with_credential_cleanup=coordinator,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.remove_button.click()

    coordinator.execute.assert_called_once_with(account)
    legacy_delete.execute.assert_not_called()

    assert repository.all() == (account,)
    assert page.account_list.count() == 1
    assert page.account_list.selected_account() == account
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account removal failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message
