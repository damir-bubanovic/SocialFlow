from socialflow.core.graph_api_error import GraphApiError
from enum import Enum

from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
    PublisherNotConfiguredError,
    PublicationOutcomeUnknownError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)


class ErrorCategory(str, Enum):
    """Classification of a publishing failure."""

    TRANSIENT = "transient"
    PERMANENT = "permanent"
    UNKNOWN = "unknown"
    OUTCOME_UNKNOWN = "outcome_unknown"


class ErrorClassifier:
    """Classify publishing failures without changing retry behavior."""

    @staticmethod
    def classify(error: Exception) -> ErrorCategory:
        """Return the category associated with a publishing error."""
        if isinstance(error, PublicationOutcomeUnknownError):
            return ErrorCategory.OUTCOME_UNKNOWN

        if isinstance(error, (ConnectionError, TimeoutError)):
            return ErrorCategory.TRANSIENT

        if isinstance(error, GraphApiError):
            return (
                ErrorCategory.TRANSIENT
                if error.is_transient
                else ErrorCategory.PERMANENT
            )

        if isinstance(
                error,
                (
                    FacebookPageAccessError,
                    InstagramAccountAccessError,
                    EmptyPostError,
                    ImagePreparationNotConfiguredError,
                    PublisherNotConfiguredError,
                ),
        ):
            return ErrorCategory.PERMANENT

        return ErrorCategory.UNKNOWN
