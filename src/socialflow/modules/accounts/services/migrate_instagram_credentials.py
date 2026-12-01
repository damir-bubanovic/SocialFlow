from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)


class MigrateInstagramCredentials:
    """Migrate legacy Instagram credentials to identity-bound keys."""

    def __init__(
        self,
        credential_store: CredentialStore,
    ) -> None:
        self._credential_store = credential_store

    def execute(self, account: Account) -> None:
        """Migrate credentials without overwriting an existing identity token."""
        if account.destination != PublishingDestination.INSTAGRAM:
            return

        config = account.instagram_config

        if config is None or not config.is_complete():
            return

        legacy_key = InstagramCredentialKeys.access_token(account)
        identity_key = InstagramCredentialKeys.identity_bound_access_token(
            account
        )

        try:
            legacy_token = self._credential_store.get(legacy_key)

            if legacy_token is None:
                return

            identity_token = self._credential_store.get(identity_key)

            if identity_token is None:
                self._credential_store.save(
                    key=identity_key,
                    secret=legacy_token,
                )

            self._credential_store.delete(legacy_key)

        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely migrate Instagram credentials."
            ) from exc