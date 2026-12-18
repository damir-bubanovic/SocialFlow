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


class GetFacebookCredentials:
    """Retrieve Facebook access tokens from secure storage."""

    def __init__(self, credential_store: CredentialStore) -> None:
        self._credential_store = credential_store

    def execute(self, account: Account) -> str | None:
        """Retrieve the Page access token used for publishing."""
        return self._get(
            account,
            FacebookCredentialKeys.page_access_token(account),
        )

    def get_user_access_token(
        self,
        account: Account,
    ) -> str | None:
        """Retrieve the saved User access token."""
        return self._get(
            account,
            FacebookCredentialKeys.user_access_token(account),
        )

    def _get(
        self,
        account: Account,
        key: str,
    ) -> str | None:
        """Retrieve a Facebook credential."""
        if account.destination != PublishingDestination.FACEBOOK:
            raise ValueError("Account must be a Facebook account.")

        try:
            return self._credential_store.get(key)
        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely retrieve Facebook credentials."
            ) from exc