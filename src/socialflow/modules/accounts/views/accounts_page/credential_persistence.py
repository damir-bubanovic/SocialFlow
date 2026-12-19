"""Coordinate secure credential persistence for account workflows."""

from collections.abc import Callable

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.save_facebook_credentials import SaveFacebookCredentials
from socialflow.modules.accounts.services.save_instagram_credentials import SaveInstagramCredentials
from socialflow.modules.accounts.views.account_form import AccountForm


class AccountCredentialPersistence:
    """Persist provider credentials supplied through account workflows."""

    def __init__(
        self,
        *,
        account_form: AccountForm,
        save_facebook_credentials: Callable[
            [], SaveFacebookCredentials | None
        ],
        save_instagram_credentials: Callable[
            [], SaveInstagramCredentials | None
        ],
    ) -> None:
        self.account_form = account_form
        self._resolve_save_facebook_credentials = (
            save_facebook_credentials
        )
        self._resolve_save_instagram_credentials = (
            save_instagram_credentials
        )

    @property
    def _save_facebook_credentials(self) -> SaveFacebookCredentials | None:
        return self._resolve_save_facebook_credentials()

    @property
    def _save_instagram_credentials(self) -> SaveInstagramCredentials | None:
        return self._resolve_save_instagram_credentials()

    def save_selected_facebook_page_token(
        self,
        account: Account,
    ) -> None:
        """Store a selected Facebook Page token securely."""
        if account.destination != PublishingDestination.FACEBOOK:
            return

        token = self.account_form.selected_facebook_page_token()
        if not token:
            return

        service = self._save_facebook_credentials
        if service is None:
            raise CredentialStorageError(
                "Secure Facebook credential storage is unavailable."
            )

        service.execute(account, token)

    def save_facebook_user_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save the supplied Facebook User token securely."""
        if account.destination != PublishingDestination.FACEBOOK:
            return False

        if not access_token.strip():
            return False

        service = self._save_facebook_credentials

        if service is None:
            raise CredentialStorageError(
                "Secure Facebook credential storage is unavailable."
            )

        return service.save_user_access_token(
            account,
            access_token,
        )

    def save_instagram_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save a supplied Instagram token securely."""
        if account.destination != PublishingDestination.INSTAGRAM:
            return False

        if not access_token.strip():
            return False

        service = self._save_instagram_credentials
        if service is None:
            raise CredentialStorageError(
                "Secure Instagram credential storage is unavailable."
            )

        return service.execute(account, access_token)

    def save_instagram_user_access_token(
        self,
        account: Account,
        access_token: str,
    ) -> bool:
        """Save the supplied Instagram discovery User token."""
        if account.destination != PublishingDestination.INSTAGRAM:
            return False

        if not access_token.strip():
            return False

        service = self._save_instagram_credentials

        if service is None:
            raise CredentialStorageError(
                "Secure Instagram credential storage is unavailable."
            )

        return service.save_user_access_token(
            account,
            access_token,
        )