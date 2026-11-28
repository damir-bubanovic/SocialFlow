
"""Resolve account dependencies for cross-platform publishing."""

from collections.abc import Sequence

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account


class PublicationDependencyResolver:
    """Resolve dependencies between selected publishing accounts."""

    @staticmethod
    def resolve_facebook_account(
        *,
        accounts: Sequence[Account],
    ) -> Account:
        """Return the single selected Facebook account."""

        facebook_accounts = [
            account
            for account in accounts
            if account.destination is PublishingDestination.FACEBOOK
        ]

        if not facebook_accounts:
            raise ValueError(
                "A Facebook account is required for "
                "Facebook-backed Instagram publishing."
            )

        if len(facebook_accounts) > 1:
            raise ValueError(
                "Multiple Facebook accounts are selected. "
                "The Facebook publishing dependency is ambiguous."
            )

        return facebook_accounts[0]
