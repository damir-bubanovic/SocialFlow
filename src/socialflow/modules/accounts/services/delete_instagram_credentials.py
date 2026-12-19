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


class DeleteInstagramCredentials:
    """Delete Instagram access tokens from secure storage."""

    def __init__(self, credential_store: CredentialStore) -> None:
        self._credential_store = credential_store

    def execute(self, account: Account) -> None:
        """Delete the identity-bound publishing access token."""
        if account.destination != PublishingDestination.INSTAGRAM:
            raise ValueError("Account must be an Instagram account.")

        self._delete(
            InstagramCredentialKeys.identity_bound_access_token(account)
        )

    def delete_user_access_token(
        self,
        account: Account,
    ) -> None:
        """Delete the saved Meta User discovery token."""
        self._delete(
            InstagramCredentialKeys.user_access_token(account)
        )

    def delete_account_credentials(
        self,
        account: Account,
    ) -> None:
        """Delete all credentials associated with an Instagram account."""
        for key in InstagramCredentialKeys.account_cleanup_keys(
            account
        ):
            self._delete(key)

    def _delete(self, key: str) -> None:
        """Delete an Instagram credential."""
        try:
            self._credential_store.delete(key)
        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely delete Instagram credentials."
            ) from exc