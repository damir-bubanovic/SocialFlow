from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)


class SaveFacebookCredentials:
    """Save Facebook access tokens in secure storage."""

    def __init__(self, credential_store: CredentialStore) -> None:
        self._credential_store = credential_store

    def execute(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save the Page access token used for publishing."""
        return self._save(
            account,
            access_token,
            FacebookCredentialKeys.page_access_token(account),
        )

    def save_user_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save the User access token used for discovery."""
        return self._save(
            account,
            access_token,
            FacebookCredentialKeys.user_access_token(account),
        )

    def _save(
        self,
        account: Account,
        access_token: str,
        key: str,
    ) -> bool:
        """Save a non-empty Facebook credential."""
        if account.destination != PublishingDestination.FACEBOOK:
            raise ValueError("Account must be a Facebook account.")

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
                "Could not securely save Facebook credentials."
            ) from exc

        return True