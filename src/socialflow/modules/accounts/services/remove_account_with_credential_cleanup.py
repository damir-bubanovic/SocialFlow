from uuid import UUID

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.repositories.account_repository import (
    AccountRepository,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.errors import (
    AccountCredentialCleanupIncompleteError,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.remove_account import (
    RemoveAccount,
)
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)


class RemoveAccountWithCredentialCleanup:
    """Remove accounts while retaining recoverable credential cleanup intent."""

    def __init__(
        self,
        remove_account: RemoveAccount,
        account_repository: AccountRepository,
        cleanup_repository: JsonPendingCredentialCleanupRepository,
        credential_store: CredentialStore,
    ) -> None:
        self._remove_account = remove_account
        self._account_repository = account_repository
        self._cleanup_repository = cleanup_repository
        self._credential_store = credential_store

    def execute(self, account: Account) -> None:
        """Remove an account and clean up its stored credentials."""
        keys = self._credential_keys(account)

        if not keys:
            self._remove_account.execute(account)
            return

        # Verify account existence before recording cleanup intent.
        if account not in self._account_repository.all():
            self._remove_account.execute(account)
            return

        # Record all cleanup intents before removing account metadata.
        for key in keys:
            self._cleanup_repository.add(key)

        self._remove_account.execute(account)

        try:
            for key in keys:
                self._delete_credential(key)
                self._cleanup_repository.remove(key)
        except Exception as exc:
            raise AccountCredentialCleanupIncompleteError(
                "Account removed, but credential cleanup is incomplete."
            ) from exc

    def recover_pending(self) -> None:
        """Recover pending cleanup without deleting active credentials."""
        pending = self._cleanup_repository.all()

        for key in pending:
            # Recheck the repository before every deletion.
            accounts = self._account_repository.all()

            parts = key.split(":")
            platform = parts[0]
            account_id = UUID(parts[1])

            credential_is_active = False

            for account in accounts:
                if (
                        account.id.value != account_id
                        or account.destination.value != platform
                ):
                    continue

                if len(parts) == 3:
                    # Preserve existing legacy credential behavior.
                    credential_is_active = True
                    break

                config = account.instagram_config

                if config is None or not config.is_complete():
                    # An incomplete account has no active bound identity.
                    # Journaled replacement credentials can be discarded.
                    continue

                active_key = (
                    InstagramCredentialKeys.identity_bound_access_token(
                        account
                    )
                )

                if key == active_key:
                    credential_is_active = True
                    break

            if credential_is_active:
                # Preserve the active credential and clear stale intent.
                self._cleanup_repository.remove(key)
                continue

            self._delete_credential(key)
            self._cleanup_repository.remove(key)

    def _delete_credential(self, key: str) -> None:
        try:
            self._credential_store.delete(key)
        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely delete account credentials."
            ) from exc

    @staticmethod
    def _credential_keys(account: Account) -> tuple[str, ...]:
        if account.destination == PublishingDestination.FACEBOOK:
            return (
                FacebookCredentialKeys.page_access_token(account),
                FacebookCredentialKeys.user_access_token(account),
            )

        if account.destination == PublishingDestination.WORDPRESS:
            return (
                WordPressCredentialKeys.application_password(account),
            )

        if account.destination == PublishingDestination.INSTAGRAM:
            legacy_key = InstagramCredentialKeys.access_token(account)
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