from dataclasses import replace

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
    AccountNotFoundError,
    InvalidAccountError,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.update_account import (
    UpdateAccount,
)


class InstagramIdentityCleanupIncompleteError(CredentialStorageError):
    """Instagram identity changed, but credential cleanup is incomplete."""


class UpdateInstagramAccountIdentity:
    """Replace an Instagram identity with recoverable credential staging."""

    def __init__(
        self,
        update_account: UpdateAccount,
        account_repository: AccountRepository,
        cleanup_repository: JsonPendingCredentialCleanupRepository,
        credential_store: CredentialStore,
    ) -> None:
        self._update_account = update_account
        self._account_repository = account_repository
        self._cleanup_repository = cleanup_repository
        self._credential_store = credential_store

    def execute(
        self,
        current: Account,
        updated: Account,
        access_token: str,
    ) -> None:
        """Replace an Instagram identity while preserving its account UUID."""
        if (
            current.destination != PublishingDestination.INSTAGRAM
            or updated.destination != PublishingDestination.INSTAGRAM
        ):
            raise InvalidAccountError(
                "Instagram identity replacement requires Instagram accounts."
            )

        if current not in self._account_repository.all():
            raise AccountNotFoundError(
                "Account could not be found."
            )

        if not updated.has_name():
            raise InvalidAccountError(
                "Account name cannot be empty."
            )

        if (
            not isinstance(access_token, str)
            or not access_token.strip()
        ):
            raise InvalidAccountError(
                "Instagram identity replacement requires an access token."
            )

        current_config = current.instagram_config
        updated_config = updated.instagram_config

        repairing_incomplete_identity = (
                current_config is None
                or not current_config.is_complete()
        )

        if (
            updated_config is None
            or not updated_config.is_complete()
        ):
            raise InvalidAccountError(
                "Replacement Instagram account configuration is incomplete."
            )

        replacement = replace(updated, id=current.id)

        old_key = (
            None
            if repairing_incomplete_identity
            else InstagramCredentialKeys.identity_bound_access_token(
                current
            )
        )
        new_key = InstagramCredentialKeys.identity_bound_access_token(
            replacement
        )
        legacy_key = InstagramCredentialKeys.access_token(current)

        if old_key == new_key:
            raise InvalidAccountError(
                "The Instagram user ID has not changed."
            )

        pending = self._cleanup_repository.all()

        account_key_prefix = f"instagram:{current.id}:"

        if any(
                key.startswith(account_key_prefix)
                for key in pending
        ):
            raise CredentialStorageError(
                "Instagram credentials have pending cleanup."
            )

        try:
            legacy_token = self._credential_store.get(legacy_key)
            existing_token = self._credential_store.get(new_key)
        except Exception as exc:
            raise CredentialStorageError(
                "Could not securely inspect Instagram credentials."
            ) from exc

        if (
                legacy_token is not None
                and not repairing_incomplete_identity
        ):
            raise CredentialStorageError(
                "Legacy Instagram credentials must be migrated first."
            )

        if existing_token is not None:
            raise CredentialStorageError(
                "Replacement Instagram credentials already exist."
            )

        # Persist cleanup intents before staging credentials.
        if old_key is not None:
            self._cleanup_repository.add(old_key)

        self._cleanup_repository.add(new_key)

        try:
            self._credential_store.save(
                key=new_key,
                secret=access_token.strip(),
            )
        except Exception as exc:
            # The credential store may have written the token before
            # raising. Retain both intents for safe recovery.
            raise CredentialStorageError(
                "Could not securely save replacement Instagram credentials."
            ) from exc

        if repairing_incomplete_identity and legacy_token is not None:
            try:
                self._credential_store.delete(legacy_key)
            except Exception as exc:
                raise CredentialStorageError(
                    "Could not securely discard legacy Instagram credentials."
                ) from exc

        # If persistence raises, retain cleanup intents.
        # Recovery will inspect the persisted account identity before
        # deciding which credential must be preserved.
        self._update_account.execute(current, replacement)

        try:
            if old_key is not None:
                self._credential_store.delete(old_key)
                self._cleanup_repository.remove(old_key)

            self._cleanup_repository.remove(new_key)
        except Exception as exc:
            raise InstagramIdentityCleanupIncompleteError(
                "Instagram identity updated, but credential "
                "cleanup is incomplete."
            ) from exc