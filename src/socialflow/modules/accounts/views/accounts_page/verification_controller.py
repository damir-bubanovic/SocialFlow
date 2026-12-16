"""Structural contract for account verification controllers."""

from typing import Protocol

from socialflow.modules.accounts.models.account import Account


class VerificationController(Protocol):
    """Expose the operations required by verification orchestration."""

    @property
    def is_running(self) -> bool:
        """Report whether a verification request is active."""
        ...

    def start(self, account: Account) -> None:
        """Start connection verification for an account."""
        ...
