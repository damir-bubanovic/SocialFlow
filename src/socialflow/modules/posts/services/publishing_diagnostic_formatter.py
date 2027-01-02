"""Format safe publishing-specific diagnostic information."""

from socialflow.core.graph_api_error import GraphApiError
from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)
from socialflow.modules.posts.services.error_classifier import (
    ErrorClassifier,
)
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


class PublishingDiagnosticFormatter:
    """Produce safe diagnostic information for publishing failures."""

    @staticmethod
    def format(error: Exception) -> str:
        """Return diagnostic details and publishing classification."""
        category = ErrorClassifier.classify(error)

        return " | ".join(
            (
                DiagnosticFormatter.format(error),
                f"category={category.value}",
                (
                    "reason="
                    + PublishingDiagnosticFormatter._describe(error)
                ),
            )
        )

    @staticmethod
    def _describe(error: Exception) -> str:
        """Return a predefined description without sensitive details."""
        if isinstance(error, PublicationOutcomeUnknownError):
            return (
                "Remote publication could not be confirmed. "
                "Check the destination before retrying."
            )

        if isinstance(error, FacebookPageAccessError):
            return "Facebook Page credentials could not be verified."

        if isinstance(error, InstagramAccountAccessError):
            return "Instagram account credentials could not be verified."

        if isinstance(error, GraphApiError):
            if error.code == 190:
                return "Access token expired or invalid."

            if error.code in (10, 200):
                return "Insufficient platform permissions."

            if error.is_transient:
                return "Temporary platform API failure."

            return "Platform API request failed."

        if isinstance(error, EmptyPostError):
            return "The post is empty."

        if isinstance(error, PublisherNotConfiguredError):
            return "No publisher is configured for the destination."

        if isinstance(error, ImagePreparationNotConfiguredError):
            return "Image preparation is not configured."

        if isinstance(error, TimeoutError):
            return "The publishing operation timed out."

        if isinstance(error, ConnectionError):
            return "A publishing connection failed."

        if isinstance(error, PermissionError):
            return "A required operation was denied."

        if isinstance(error, OSError):
            return "An operating system or input/output operation failed."

        if isinstance(error, ValueError):
            return "Publishing encountered an invalid value."

        return "An unexpected publishing error occurred."