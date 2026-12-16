"""Own the active account verification request context."""

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account


class ActiveVerificationContext:
    """Capture and clear the originating verification request."""

    def __init__(self) -> None:
        self.credential_key: str | None = None
        self.credential_revision: int | None = None
        # Preserve the original account identity, destination,
        # and connection configuration throughout verification.
        self.account_id = None
        self.destination: (
                PublishingDestination | None
        ) = None
        self.account: Account | None = None

    def begin(
        self,
        account: Account,
        credential_key: str | None,
        credential_revision: int | None,
    ) -> None:
        """Capture the original verification request."""
        self.credential_key = credential_key
        self.credential_revision = credential_revision

        # Keep the original account identity, destination,
        # and connection configuration throughout verification.
        self.account_id = account.id
        self.destination = account.destination
        self.account = account

    def finish(
        self,
        destination: PublishingDestination,
    ) -> bool:
        """Clear context only for the originating provider."""
        if self.account_id is None:
            return False

        if self.destination != destination:
            return False

        self.account_id = None
        self.destination = None
        self.account = None
        self.credential_key = None
        self.credential_revision = None
        return True

    def credential_context(
        self,
    ) -> tuple[str | None, int | None]:
        """Return the captured credential identity and revision."""
        return self.credential_key, self.credential_revision
