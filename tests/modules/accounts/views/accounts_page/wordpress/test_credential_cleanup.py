from unittest.mock import Mock
import pytest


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
from socialflow.modules.accounts.services.delete_wordpress_credentials import (
    DeleteWordPressCredentials,
)


from ..helpers import InMemoryAccountRepository


def test_removing_wordpress_account_deletes_credentials(qtbot) -> None:
    """Removing a WordPress account must delete its stored credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)
    page.remove_button.click()

    assert repository.all() == ()
    credential_service.execute.assert_called_once_with(account)


def test_failed_wordpress_account_removal_does_not_delete_credentials(
    qtbot,
) -> None:
    """Failed account removal must not delete stored credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    # Simulate an account that no longer exists in the repository.
    repository.remove(account)

    page.remove_button.click()

    # The removal operation failed, so credentials must be preserved.
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "error"


def test_wordpress_credential_deletion_failure_after_account_removal(
    qtbot,
) -> None:
    """Credential deletion failure must not undo account removal."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    credential_service.execute.side_effect = CredentialStorageError(
        "Could not securely delete WordPress credentials."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    with qtbot.waitSignal(page.accounts_changed):
        page.remove_button.click()

    # Account removal succeeded despite credential deletion failure.
    assert repository.all() == ()
    assert page.account_list.count() == 0

    # Secure credential deletion was attempted.
    credential_service.execute.assert_called_once_with(account)

    # The UI reports the incomplete cleanup operation.
    assert page.account_status.property("status") == "error"

    # The form and selection are reset.
    assert page.account_list.selected_account() is None
    assert page.account_form.name_input.text() == ""


def test_converting_wordpress_to_facebook_deletes_credentials(
    qtbot,
) -> None:
    """Converting away from WordPress must delete obsolete credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    original_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(original_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    facebook_index = page.account_form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )
    assert facebook_index >= 0

    page.account_form.destination_input.setCurrentIndex(facebook_index)
    page.account_form.name_input.setText("My Facebook")

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.destination == PublishingDestination.FACEBOOK
    assert updated_account.id == original_account.id

    # Delete credentials using the original WordPress account.
    credential_service.execute.assert_called_once_with(original_account)

    assert page.account_status.property("status") == "success"


def test_converting_wordpress_to_instagram_deletes_credentials(
    qtbot,
) -> None:
    """WordPress-to-Instagram conversion must remove old credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    original_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(original_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    instagram_index = page.account_form.destination_input.findData(
        PublishingDestination.INSTAGRAM
    )
    assert instagram_index >= 0

    page.account_form.destination_input.setCurrentIndex(instagram_index)
    page.account_form.name_input.setText("My Instagram")

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.name == "My Instagram"
    assert updated_account.destination == PublishingDestination.INSTAGRAM
    assert updated_account.id == original_account.id

    credential_service.execute.assert_called_once_with(original_account)

    assert page.account_status.property("status") == "success"


def test_failed_wordpress_conversion_does_not_delete_credentials(
    qtbot,
) -> None:
    """Failed account conversion must preserve WordPress credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    original_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    existing_facebook = Account(
        name="Existing Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    repository.add(original_account)
    repository.add(existing_facebook)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    facebook_index = page.account_form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )
    assert facebook_index >= 0

    page.account_form.destination_input.setCurrentIndex(facebook_index)

    # Use an existing account name to trigger a duplicate-account error.
    page.account_form.name_input.setText("Existing Facebook")

    page.update_button.click()

    # The failed update must leave both accounts unchanged.
    assert repository.all() == (
        original_account,
        existing_facebook,
    )

    # No credential cleanup should occur.
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "error"


def test_wordpress_credential_deletion_failure_after_conversion(
    qtbot,
) -> None:
    """Credential cleanup failure must not undo account conversion."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    original_account = Account(
        name="My WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(original_account)

    credential_service.execute.side_effect = CredentialStorageError(
        "Could not securely delete WordPress credentials."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    facebook_index = page.account_form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )
    assert facebook_index >= 0

    page.account_form.destination_input.setCurrentIndex(facebook_index)
    page.account_form.name_input.setText("My Facebook")

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()

    # Account conversion succeeded despite credential cleanup failure.
    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.name == "My Facebook"
    assert updated_account.destination == PublishingDestination.FACEBOOK
    assert updated_account.id == original_account.id

    # Credential deletion was attempted using the original account.
    credential_service.execute.assert_called_once_with(original_account)

    # The UI must report the incomplete cleanup operation.
    assert page.account_status.property("status") == "error"

    # The account list must reflect the successful conversion.
    assert page.account_list.count() == 1
    assert page.account_list.item(0).text() == "My Facebook - Facebook"

    # The form and selection must be reset.
    assert page.account_list.selected_account() is None
    assert page.account_form.name_input.text() == ""


def test_updating_wordpress_account_does_not_delete_credentials(
    qtbot,
) -> None:
    """Updating a WordPress account must preserve its stored credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    original_account = Account(
        name="Original WordPress",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(original_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    # Change only the account name.
    page.account_form.name_input.setText("Updated WordPress")

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.name == "Updated WordPress"
    assert updated_account.destination == PublishingDestination.WORDPRESS
    assert updated_account.id == original_account.id

    # Renaming a WordPress account must not delete its credentials.
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "success"


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_removing_non_wordpress_account_does_not_delete_credentials(
    qtbot,
    destination: PublishingDestination,
) -> None:
    """Removing other platforms must not delete WordPress credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=DeleteWordPressCredentials)

    account = Account(
        name="Non-WordPress Account",
        destination=destination,
    )
    repository.add(account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        delete_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    with qtbot.waitSignal(page.accounts_changed):
        page.remove_button.click()

    # The account must be removed successfully.
    assert repository.all() == ()
    assert page.account_list.count() == 0

    # No WordPress credentials should be touched.
    credential_service.execute.assert_not_called()

    assert page.account_status.property("status") == "success"
