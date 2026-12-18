"""Account updates with recoverable credential cleanup."""

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.repositories.account_repository import (
    AccountRepository,
)
from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.update_account import (
    UpdateAccount,
)


class AccountConversionCleanupIncompleteError(
    CredentialStorageError,
):
    """Account update succeeded, but old credential cleanup failed."""


class UpdateAccountWithCredentialCleanup:
    """Update accounts with recoverable provider credential cleanup."""

    def __init__(
        self,
        update_account: UpdateAccount,
        cleanup_repository: JsonPendingCredentialCleanupRepository,
        credential_store: CredentialStore,
        account_repository: AccountRepository,
    ) -> None:
        self._update_account = update_account
        self._cleanup_repository = cleanup_repository
        self._credential_store = credential_store
        self._account_repository = account_repository

    def execute(
        self,
        current: Account,
        updated: Account,
    ) -> None:
        """Update account metadata and remove obsolete credentials."""
        converting = (
            current.destination != updated.destination
            and current.destination in (
                PublishingDestination.FACEBOOK,
                PublishingDestination.INSTAGRAM,
            )
        )

        if not converting:
            self._update_account.execute(current, updated)
            return

        keys = self._credential_keys(current)

        # Record cleanup intent before changing account metadata.
        for key in keys:
            self._cleanup_repository.add(key)

        try:
            self._update_account.execute(current, updated)

        except Exception:
            # The metadata update may have partially completed.
            # Inspect the persisted state before clearing cleanup intent.
            try:
                accounts = self._account_repository.all()

                original_provider_still_exists = any(
                    account.id == current.id
                    and account.destination == current.destination
                    for account in accounts
                )

                if original_provider_still_exists:
                    for key in keys:
                        self._cleanup_repository.remove(key)

            except (OSError, AccountStorageError, ValueError):
                # Preserve cleanup intent for startup recovery.
                pass

            raise

        # Metadata is now associated with another provider.
        try:
            for key in keys:
                self._credential_store.delete(key)
                self._cleanup_repository.remove(key)

        except Exception as exc:
            raise AccountConversionCleanupIncompleteError(
                "Account updated, but credential cleanup is incomplete."
            ) from exc

    @staticmethod
    def _credential_keys(
        account: Account,
    ) -> tuple[str, ...]:
        """Resolve credentials belonging to the original provider."""

        if account.destination == PublishingDestination.FACEBOOK:
            return (
                FacebookCredentialKeys.page_access_token(account),
                FacebookCredentialKeys.user_access_token(account),
            )

        if account.destination == PublishingDestination.INSTAGRAM:
            legacy_key = (
                InstagramCredentialKeys.access_token(account)
            )

            config = account.instagram_config

            if config is None or not config.is_complete():
                return (legacy_key,)

            identity_key = (
                InstagramCredentialKeys.identity_bound_access_token(
                    account
                )
            )

            return legacy_key, identity_key

        return ()