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
from ...helpers import InMemoryAccountRepository


def test_converting_facebook_account_to_wordpress_saves_credentials(
    qtbot,
) -> None:
    """Converting an account must save credentials with its original UUID."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(wraps=SaveWordPressCredentials(
        credential_store=Mock(),
    ))

    original_account = Account(
        name="My Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(original_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    wordpress_index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    assert wordpress_index >= 0

    page.account_form.destination_input.setCurrentIndex(
        wordpress_index
    )
    page.account_form.name_input.setText("My WordPress")
    page.account_form.wordpress_application_password_input.setText(
        "new-wordpress-password"
    )

    page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]
    assert updated_account.destination == PublishingDestination.WORDPRESS
    assert updated_account.id == original_account.id

    credential_service.execute.assert_called_once_with(
        updated_account,
        "new-wordpress-password",
    )


def test_converting_instagram_account_to_wordpress_saves_credentials(
    qtbot,
) -> None:
    """Instagram-to-WordPress conversion preserves the account UUID."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(
        wraps=SaveWordPressCredentials(
            credential_store=Mock(),
        )
    )

    original_account = Account(
        name="My Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(original_account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    wordpress_index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    assert wordpress_index >= 0

    page.account_form.destination_input.setCurrentIndex(
        wordpress_index
    )
    page.account_form.name_input.setText("My WordPress")
    page.account_form.wordpress_application_password_input.setText(
        "instagram-conversion-password"
    )

    page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.name == "My WordPress"
    assert updated_account.destination == PublishingDestination.WORDPRESS
    assert updated_account.id == original_account.id

    credential_service.execute.assert_called_once_with(
        updated_account,
        "instagram-conversion-password",
    )


def test_converting_wordpress_account_to_facebook_does_not_save_credentials(
    qtbot,
) -> None:
    """Converting away from WordPress must not save WordPress credentials."""
    repository = InMemoryAccountRepository()
    credential_service = Mock(spec=SaveWordPressCredentials)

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
        save_wordpress_credentials=credential_service,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    facebook_index = page.account_form.destination_input.findData(
        PublishingDestination.FACEBOOK
    )
    assert facebook_index >= 0

    page.account_form.destination_input.setCurrentIndex(
        facebook_index
    )
    page.account_form.name_input.setText("My Facebook")

    page.update_button.click()

    assert len(repository.all()) == 1

    updated_account = repository.all()[0]

    assert updated_account.name == "My Facebook"
    assert updated_account.destination == PublishingDestination.FACEBOOK
    assert updated_account.id == original_account.id

    credential_service.execute.assert_not_called()
