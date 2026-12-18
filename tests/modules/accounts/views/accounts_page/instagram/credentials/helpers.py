from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import (
    UpdateInstagramAccountIdentity,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.update_account_with_credential_cleanup import (
    UpdateAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.views.accounts_page import AccountsPage


class FakeCredentialStore(CredentialStore):
    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_save = False

    def save(self, key: str, secret: str) -> None:
        if self.fail_save:
            raise RuntimeError("Simulated secure storage failure")
        self.secrets[key] = secret

    def get(self, key: str) -> str | None:
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        self.secrets.pop(key, None)


def create_page(
    store: FakeCredentialStore,
    tmp_path,
) -> tuple[AccountsPage, InMemoryAccountRepository]:
    repository = InMemoryAccountRepository()

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json",
    )
    update_account = UpdateAccount(repository)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=update_account,
        save_instagram_credentials=SaveInstagramCredentials(store),
        get_instagram_credentials=GetInstagramCredentials(store),
        delete_instagram_credentials=DeleteInstagramCredentials(store),
        update_instagram_account_identity=(
            UpdateInstagramAccountIdentity(
                update_account=update_account,
                account_repository=repository,
                cleanup_repository=journal,
                credential_store=store,
            )
        ),
    )
    return page, repository


def create_page_with_conversion_cleanup(
    store: FakeCredentialStore,
    tmp_path,
) -> tuple[
    AccountsPage,
    InMemoryAccountRepository,
    JsonPendingCredentialCleanupRepository,
]:
    repository = InMemoryAccountRepository()
    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json",
    )
    update_account = UpdateAccount(repository)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=update_account,
        save_instagram_credentials=SaveInstagramCredentials(store),
        get_instagram_credentials=GetInstagramCredentials(store),
        delete_instagram_credentials=DeleteInstagramCredentials(store),
        save_facebook_credentials=SaveFacebookCredentials(store),
        get_facebook_credentials=GetFacebookCredentials(store),
        delete_facebook_credentials=DeleteFacebookCredentials(store),
        update_account_with_credential_cleanup=(
            UpdateAccountWithCredentialCleanup(
                update_account=update_account,
                cleanup_repository=journal,
                credential_store=store,
                account_repository=repository,
            )
        ),
    )
    return page, repository, journal


def select_platform(
    page: AccountsPage,
    destination: PublishingDestination,
) -> None:
    index = page.account_form.destination_input.findData(destination)
    assert index >= 0
    page.account_form.destination_input.setCurrentIndex(index)


def create_instagram_account(
    page: AccountsPage,
    *,
    token: str = "original-secret-token",
) -> None:
    select_platform(page, PublishingDestination.INSTAGRAM)
    page.account_form.name_input.setText("Instagram Account")
    page.account_form.instagram_user_id_input.setText("12345")
    page.account_form.instagram_username_input.setText("example_user")
    page.account_form.instagram_access_token_input.setText(token)
    page.account_form.add_button.click()
