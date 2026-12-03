from enum import Enum

from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
    PublisherNotConfiguredError,
    PublicationOutcomeUnknownError,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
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

        if isinstance(error, (FacebookApiError, InstagramApiError)):
            return (
                ErrorCategory.TRANSIENT
                if error.is_transient
                else ErrorCategory.PERMANENT
            )

        if isinstance(
                error,
                (
                        EmptyPostError,
                        ImagePreparationNotConfiguredError,
                        PublisherNotConfiguredError,
                ),
        ):
            return ErrorCategory.PERMANENT

        return ErrorCategory.UNKNOWN
