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
from socialflow.modules.accounts.services.save_wordpress_credentials import (
    SaveWordPressCredentials,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from ...helpers import InMemoryAccountRepository


def test_accounts_page_saves_wordpress_password_after_add(qtbot) -> None:
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_form.name_input.setText("My WordPress Site")

    index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    page.account_form.destination_input.setCurrentIndex(index)

    page.account_form.wordpress_application_password_input.setText(
        "test-application-password"
    )

    page.account_form.add_button.click()

    assert len(repository.all()) == 1

    saved_account = repository.all()[0]

    credential_service.execute.assert_called_once_with(
        saved_account,
        "test-application-password",
    )


def test_accounts_page_saves_wordpress_password_after_update(qtbot) -> None:
    """Updating WordPress credentials must preserve the account UUID."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    # Create an existing WordPress account.
    account = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    # Refresh the account list and select the account.
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    # Change the account name and application password.
    page.account_form.name_input.setText("Updated WordPress")
    page.account_form.wordpress_application_password_input.setText(
        "new-application-password"
    )

    page.update_button.click()

    # The account must still exist with its updated name.
    assert len(repository.all()) == 1
    assert repository.all()[0].name == "Updated WordPress"

    # Credentials must be saved using the original account UUID.
    credential_service.execute.assert_called_once_with(
        repository.all()[0],
        "new-application-password",
    )


def test_failed_wordpress_account_add_does_not_save_credentials(
    qtbot,
) -> None:
    """A rejected account must not trigger credential storage."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    existing_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(existing_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_form.name_input.setText("My WordPress")

    index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    page.account_form.destination_input.setCurrentIndex(index)

    page.account_form.wordpress_application_password_input.setText(
        "should-not-be-saved"
    )

    page.account_form.add_button.click()

    assert len(repository.all()) == 1
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "error"


def test_failed_wordpress_account_update_does_not_save_credentials(
    qtbot,
) -> None:
    """A rejected account update must not trigger credential storage."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    original_account = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    existing_account = Account(
        name="Existing WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    repository.add(original_account)
    repository.add(existing_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    # Select the account that will be updated.
    page.account_list.setCurrentRow(0)

    # Attempt to rename it to an existing account name.
    page.account_form.name_input.setText("Existing WordPress")
    page.account_form.wordpress_application_password_input.setText(
        "should-not-be-saved"
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    # Both original accounts must remain unchanged.
    assert len(repository.all()) == 2
    assert repository.all()[0] == original_account
    assert repository.all()[1] == existing_account

    # No credential storage should occur.
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account update failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_handles_wordpress_credential_storage_failure(
    qtbot,
) -> None:
    """A credential failure must not hide a successful account creation."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    credential_service.execute.side_effect = CredentialStorageError(
        "Could not save WordPress credentials."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_form.name_input.setText("My WordPress")

    index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    page.account_form.destination_input.setCurrentIndex(index)

    page.account_form.wordpress_application_password_input.setText(
        "test-application-password"
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    with qtbot.waitSignal(page.accounts_changed):
        page.account_form.add_button.click()

    # Account creation succeeded before credential storage failed.
    assert len(repository.all()) == 1
    assert repository.all()[0].name == "My WordPress"

    # Credential storage was attempted.
    credential_service.execute.assert_called_once_with(
        repository.all()[0],
        "test-application-password",
    )

    # The UI must report the incomplete operation.
    assert page.account_status.property("status") == "error"

    # The account list must reflect the persisted account.
    assert page.account_list.count() == 1

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.WARNING
    assert notification.title == 'Account added with credential warning'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_handles_wordpress_credential_failure_on_update(
    qtbot,
) -> None:
    """A credential failure must not undo a successful account update."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

    account = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    credential_service.execute.side_effect = CredentialStorageError(
        "Could not save WordPress credentials."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    # Select the existing WordPress account.
    page.account_list.setCurrentRow(0)

    # Update the account name and application password.
    page.account_form.name_input.setText("Updated WordPress")
    page.account_form.wordpress_application_password_input.setText(
        "new-application-password"
    )

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()

    # The account update must remain persisted.
    assert len(repository.all()) == 1
    assert repository.all()[0].name == "Updated WordPress"

    # Credential saving must have been attempted.
    credential_service.execute.assert_called_once_with(
        repository.all()[0],
        "new-application-password",
    )

    # The UI must report the credential-storage failure.
    assert page.account_status.property("status") == "error"

    # The account list must reflect the updated account.
    assert page.account_list.count() == 1
    assert (
        page.account_list.item(0).text()
        == "Updated WordPress - WordPress"
    )

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.WARNING
    assert notification.title == 'Account updated with credential warning'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message
