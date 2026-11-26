

from socialflow.modules.accounts.repositories.account_repository import AccountRepository
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount


class InMemoryAccountRepository(AccountRepository):
    """Test repository that stores accounts in memory."""

    def __init__(self) -> None:
        self._accounts: list[Account] = []

    def all(self) -> tuple[Account, ...]:
        return tuple(self._accounts)

    def add(self, account: Account) -> None:
        self._accounts.append(account)

    def remove(self, account: Account) -> None:
        self._accounts.remove(account)

    def update(self, current: Account, updated: Account) -> None:
        index = self._accounts.index(current)
        self._accounts[index] = updated

def create_accounts_page() -> AccountsPage:
    repository = InMemoryAccountRepository()

    return AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )

def select_platform(
    page: AccountsPage,
    destination: PublishingDestination,
) -> None:
    """Select a platform using its value, not a hard-coded index."""
    index = page.account_form.destination_input.findData(destination)
    assert index >= 0
    page.account_form.destination_input.setCurrentIndex(index)
