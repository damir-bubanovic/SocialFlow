
from dataclasses import dataclass

from socialflow.modules.posts.services.error_classifier import (
    ErrorCategory,
    ErrorClassifier,
)
from socialflow.modules.accounts.models.account import Account


@dataclass(frozen=True)
class PublishResult:
    """Result of a publishing attempt for one account."""

    account: Account
    succeeded: bool
    error: Exception | None = None
    cleanup_error: Exception | None = None
    persistence_error: Exception | None = None

    @property
    def error_category(self) -> ErrorCategory | None:
        """Return the classification of the publishing failure."""
        if self.error is None:
            return None

        return ErrorClassifier.classify(self.error)

    @property
    def outcome_unknown(self) -> bool:
        """Return whether remote publication could not be confirmed."""
        return (
            not self.succeeded
            and self.error_category is ErrorCategory.OUTCOME_UNKNOWN
        )

    @property
    def retry_eligible(self) -> bool:
        """Return whether this publication is eligible for retry."""
        return not self.succeeded and not self.outcome_unknown
