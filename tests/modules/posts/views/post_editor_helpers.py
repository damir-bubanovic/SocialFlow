"""Shared PostEditor test helpers."""

from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination


def create_facebook_account() -> Account:
    return Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
