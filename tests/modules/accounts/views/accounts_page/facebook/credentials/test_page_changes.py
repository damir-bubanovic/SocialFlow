from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.facebook_page_config import (
    FacebookPageConfig,
)
from .helpers import FakeCredentialStore, create_page, create_facebook_account


def test_manual_page_id_change_deletes_old_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")
    page.update_button.click()

    account = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(account)

    assert account.facebook_config.page_id == "999"
    assert key not in store.secrets


def test_page_id_change_without_delete_service_is_rejected(qtbot) -> None:
    store = FakeCredentialStore()
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_facebook_credentials=SaveFacebookCredentials(store),
        get_facebook_credentials=GetFacebookCredentials(store),
    )
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")
    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"


def test_failed_page_token_deletion_preserves_original_page(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")

    store.fail_delete = True
    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"


def test_page_id_change_without_credential_lookup_is_rejected(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_facebook_credentials=SaveFacebookCredentials(store),
        delete_facebook_credentials=DeleteFacebookCredentials(store),
    )
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")
    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"


def test_page_id_change_without_credential_save_is_rejected(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        get_facebook_credentials=GetFacebookCredentials(store),
        delete_facebook_credentials=DeleteFacebookCredentials(store),
    )
    qtbot.addWidget(page)

    original = Account(
        name="Facebook Account",
        destination=PublishingDestination.FACEBOOK,
        facebook_config=FacebookPageConfig(
            page_id="123",
            page_name="First Page",
        ),
    )
    repository.add(original)
    store.save(
        FacebookCredentialKeys.page_access_token(original),
        "secret-page-token",
    )

    page.account_list.set_accounts(repository.all())
    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")
    page.update_button.click()

    unchanged = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"
