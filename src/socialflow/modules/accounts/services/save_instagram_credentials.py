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


class SaveInstagramCredentials:
    """Save Instagram access tokens in secure storage."""

    def __init__(self, credential_store: CredentialStore) -> None:
        self._credential_store = credential_store

    def execute(self, account: Account, access_token: str) -> bool:
        """Save the identity-bound publishing access token."""
        if account.destination != PublishingDestination.INSTAGRAM:
            raise ValueError("Account must be an Instagram account.")

        if not access_token.strip():
            return False

        return self._save(
            InstagramCredentialKeys.identity_bound_access_token(account),
            access_token,
        )

    def save_user_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save the Meta User token used for discovery."""
        return self._save(
            InstagramCredentialKeys.user_access_token(account),
            access_token,
        )

    def _save(
        self,
        key: str,
        access_token: str,
    ) -> bool:
        """Save a non-empty Instagram credential."""
        token = access_token.strip()

        if not token:
            return False

        try:
            self._credential_store.save(
                key=key,
                secret=token,
            )
        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely save Instagram credentials."
            ) from exc

        return True