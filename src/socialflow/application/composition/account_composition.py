"""Composition of account management services."""

from dataclasses import dataclass

from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import (
    UpdateInstagramAccountIdentity,
)
from socialflow.modules.accounts.services.update_account_with_credential_cleanup import (
    UpdateAccountWithCredentialCleanup,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.modules.accounts.services.migrate_instagram_credentials import (
    MigrateInstagramCredentials,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)


@dataclass(frozen=True, slots=True)
class AccountComposition:
    """Account management dependencies."""

    add_account: AddAccount
    list_accounts: ListAccounts
    remove_account: RemoveAccount
    remove_account_with_credential_cleanup: RemoveAccountWithCredentialCleanup
    update_account: UpdateAccount
    update_instagram_account_identity: UpdateInstagramAccountIdentity
    update_account_with_credential_cleanup: UpdateAccountWithCredentialCleanup


def build_account_composition(
    *,
    paths: AppPaths,
    account_repository: JsonAccountRepository,
    cleanup_repository: JsonPendingCredentialCleanupRepository,
    credential_store: RevisionTrackingCredentialStore,
) -> AccountComposition:
    """Construct account services and recover pending credentials."""
    # Account management services.
    add_account = AddAccount(account_repository)
    list_accounts = ListAccounts(account_repository)
    remove_account = RemoveAccount(account_repository)

    remove_account_with_credential_cleanup = (
        RemoveAccountWithCredentialCleanup(
            remove_account=remove_account,
            account_repository=account_repository,
            cleanup_repository=cleanup_repository,
            credential_store=credential_store,
        )
    )

    # Recover credentials left pending after interrupted account removal.
    # Never interpret missing account storage as proof of removal.
    pending_cleanup = cleanup_repository.all()

    if pending_cleanup and not paths.accounts_file.exists():
        raise OSError(
            "Account storage is missing; credential recovery aborted."
        )

    # Recovery failures abort initialization rather than risking data loss.
    remove_account_with_credential_cleanup.recover_pending()

    # Migrate legacy Instagram credentials after pending cleanup
    # recovery and before exposing account operations.
    migrate_instagram_credentials = MigrateInstagramCredentials(
        credential_store=credential_store,
    )

    for stored_account in account_repository.all():
        migrate_instagram_credentials.execute(stored_account)

    update_account = UpdateAccount(account_repository)

    update_instagram_account_identity = (
        UpdateInstagramAccountIdentity(
            update_account=update_account,
            account_repository=account_repository,
            cleanup_repository=cleanup_repository,
            credential_store=credential_store,
        )
    )

    update_account_with_credential_cleanup = (
        UpdateAccountWithCredentialCleanup(
            update_account=update_account,
            cleanup_repository=cleanup_repository,
            credential_store=credential_store,
            account_repository=account_repository,
        )
    )

    return AccountComposition(
        add_account=add_account,
        list_accounts=list_accounts,
        remove_account=remove_account,
        remove_account_with_credential_cleanup=remove_account_with_credential_cleanup,
        update_account=update_account,
        update_instagram_account_identity=update_instagram_account_identity,
        update_account_with_credential_cleanup=update_account_with_credential_cleanup,
    )
