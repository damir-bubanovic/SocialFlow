"""Resolve and validate account verification credentials."""

from collections.abc import Callable

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)


class VerificationCredentialValidator:
    """Validate credential identity and revision without exposing secrets."""

    def __init__(
        self,
        *,
        revision_provider: Callable[
            [], Callable[[str], int | None] | None
        ],
    ) -> None:
        self._resolve_revision_provider = revision_provider

    @staticmethod
    def credential_key(account: Account) -> str | None:
        """Resolve the credential key for a supported account."""
        if account.destination == PublishingDestination.WORDPRESS:
            return WordPressCredentialKeys.application_password(account)

        if account.destination == PublishingDestination.FACEBOOK:
            return FacebookCredentialKeys.page_access_token(account)

        if account.destination == PublishingDestination.INSTAGRAM:
            config = account.instagram_config

            if config is None or not config.is_complete():
                return None

            return InstagramCredentialKeys.identity_bound_access_token(
                account
            )

        return None

    def read_revision(self, key: str) -> int | None:
        """Read a stable revision without exposing provider failures."""
        provider = self._resolve_revision_provider()

        if provider is None:
            return None

        # noinspection PyBroadException
        try:
            revision = provider(key)
        except Exception:
            # Fail closed without exposing potentially sensitive details.
            return None

        if type(revision) is not int or revision < 0:
            return None

        return revision

    def revision_matches(
        self,
        *,
        active_context: Callable[
            [], tuple[str | None, int | None]
        ],
        read_revision: Callable[[str], int | None],
    ) -> bool:
        """Confirm that the original credential has not been mutated."""
        if self._resolve_revision_provider() is None:
            return True

        key, original_revision = active_context()

        if key is None or original_revision is None:
            return False

        return (
            read_revision(key)
            == original_revision
        )
