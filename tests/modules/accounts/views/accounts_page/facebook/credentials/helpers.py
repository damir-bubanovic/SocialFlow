from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.modules.facebook.models.discovered_facebook_page import (
    DiscoveredFacebookPage,
)
from socialflow.modules.facebook.models.facebook_page import FacebookPage
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.models.account import Account


class FakeCredentialStore(CredentialStore):
    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_save = False
        self.fail_delete = False

    def save(self, key: str, secret: str) -> None:
        if self.fail_save:
            raise RuntimeError("Simulated credential save failure")
        self.secrets[key] = secret

    def get(self, key: str) -> str | None:
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        if self.fail_delete:
            raise RuntimeError("Simulated credential delete failure")
        self.secrets.pop(key, None)


def create_page(
    store: FakeCredentialStore,
) -> tuple[AccountsPage, InMemoryAccountRepository]:
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        save_facebook_credentials=SaveFacebookCredentials(store),
        delete_facebook_credentials=DeleteFacebookCredentials(store),
        get_facebook_credentials=GetFacebookCredentials(store),
    )
    return page, repository


def select_platform(
    page: AccountsPage,
    destination: PublishingDestination,
) -> None:
    index = page.account_form.destination_input.findData(destination)
    assert index >= 0
    page.account_form.destination_input.setCurrentIndex(index)


def select_discovered_page(
    page: AccountsPage,
    *,
    page_id: str = "123",
    page_name: str = "First Page",
    token: str = "secret-page-token",
) -> None:
    page.account_form.set_discovered_facebook_pages(
        [
            DiscoveredFacebookPage(
                page=FacebookPage(id=page_id, name=page_name),
                access_token=token,
            )
        ]
    )
    page.account_form.facebook_page_selector.setCurrentIndex(1)


def create_facebook_account(
    page: AccountsPage,
    *,
    token: str = "secret-page-token",
) -> None:
    page.account_form.name_input.setText("Facebook Account")
    select_platform(page, PublishingDestination.FACEBOOK)
    select_discovered_page(page, token=token)
    page.account_form.add_button.click()
