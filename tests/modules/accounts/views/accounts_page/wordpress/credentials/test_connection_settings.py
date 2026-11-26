from unittest.mock import Mock
from PySide6.QtWidgets import QLineEdit
from socialflow.modules.accounts.services.get_wordpress_credentials import (
    GetWordPressCredentials,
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
from ...helpers import InMemoryAccountRepository, create_accounts_page


def test_accounts_page_persists_wordpress_connection_settings(
    qtbot,
) -> None:
    """Adding and editing WordPress accounts preserves connection settings."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    wordpress_index = page.account_form.destination_input.findData(
        PublishingDestination.WORDPRESS
    )
    page.account_form.destination_input.setCurrentIndex(wordpress_index)

    page.account_form.name_input.setText("My WordPress")
    page.account_form.wordpress_site_url_input.setText(
        "https://example.com"
    )
    page.account_form.wordpress_username_input.setText("admin")

    page.account_form.add_button.click()

    assert len(repository.all()) == 1

    saved = repository.all()[0]

    assert saved.wordpress_config is not None
    assert saved.wordpress_config.site_url == "https://example.com"
    assert saved.wordpress_config.username == "admin"

    # Select the saved account for editing.
    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.wordpress_site_url_input.text()
        == "https://example.com"
    )
    assert page.account_form.wordpress_username_input.text() == "admin"

    # Edit the WordPress connection settings.
    page.account_form.wordpress_site_url_input.setText(
        "https://new.example.com"
    )
    page.account_form.wordpress_username_input.setText("editor")

    page.update_button.click()

    assert len(repository.all()) == 1

    updated = repository.all()[0]

    assert updated.id == saved.id
    assert updated.wordpress_config is not None
    assert updated.wordpress_config.site_url == "https://new.example.com"
    assert updated.wordpress_config.username == "editor"


def test_accounts_page_loads_saved_wordpress_password(qtbot) -> None:
    repository = InMemoryAccountRepository()
    account = Account(
        name="WordPress Test",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    credentials = Mock(spec=GetWordPressCredentials)
    credentials.execute.return_value = "saved-test-password"

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        get_wordpress_credentials=credentials,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    password_input = page.account_form.wordpress_application_password_input

    credentials.execute.assert_called_once_with(account)
    assert password_input.text() == "saved-test-password"
    assert password_input.echoMode() == QLineEdit.EchoMode.Password


def test_accounts_page_password_show_hide(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    password_input = page.account_form.wordpress_application_password_input
    password_input.setText("example-password")

    assert password_input.echoMode() == QLineEdit.EchoMode.Password

    page.account_form.password_visibility_button.click()

    assert password_input.echoMode() == QLineEdit.EchoMode.Normal
    assert password_input.text() == "example-password"

    page.account_form.password_visibility_button.click()

    assert password_input.echoMode() == QLineEdit.EchoMode.Password
    assert password_input.text() == "example-password"


def test_accounts_page_handles_saved_password_read_failure(qtbot) -> None:
    repository = InMemoryAccountRepository()
    account = Account(
        name="WordPress Test",
        destination=PublishingDestination.WORDPRESS,
    )
    repository.add(account)

    credentials = Mock(spec=GetWordPressCredentials)
    credentials.execute.side_effect = CredentialStorageError(
        "Credential store unavailable."
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        get_wordpress_credentials=credentials,
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.wordpress_application_password_input.text()
        == ""
    )
    assert page.account_status.property("status") == "error"
