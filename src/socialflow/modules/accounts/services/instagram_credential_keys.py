from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account


class InstagramCredentialKeys:
    """Generate stable, platform-specific Instagram credential keys."""

    @staticmethod
    def access_token(account: Account) -> str:
        """Return the legacy key for an Instagram access token."""
        return f"instagram:{account.id}:access_token"

    @staticmethod
    def identity_bound_access_token(account: Account) -> str:
        """Return an access token key bound to the Instagram user ID."""
        if account.destination != PublishingDestination.INSTAGRAM:
            raise ValueError("Account is not an Instagram account.")

        config = account.instagram_config

        if config is None or not config.is_complete():
            raise ValueError(
                "Instagram account configuration is incomplete."
            )

        instagram_user_id = config.instagram_user_id.strip()

        return (
            f"instagram:{account.id}:"
            f"{instagram_user_id}:access_token"
        )