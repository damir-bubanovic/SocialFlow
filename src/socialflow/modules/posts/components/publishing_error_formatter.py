from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)
from socialflow.modules.posts.services.error_classifier import (
    ErrorCategory,
)
from socialflow.modules.posts.services.publish_result import PublishResult


class PublishingErrorFormatter:
    """Convert publishing failures into user-friendly messages."""

    @staticmethod
    def credential_message(result: PublishResult) -> str | None:
        """Return safe credential guidance for a confirmed failure."""
        if result.succeeded or result.outcome_unknown:
            return None

        error = result.error

        if isinstance(error, FacebookPageAccessError):
            return (
                "Facebook Page credentials could not be verified. "
                "Reconnect the Facebook Page in Accounts."
            )

        if isinstance(error, FacebookApiError):
            if error.code == 190:
                return (
                    "Facebook access token expired or invalid. "
                    "Reconnect the Facebook Page."
                )

            if error.code in (10, 200):
                return (
                    "Facebook Page permissions are insufficient. "
                    "Check the Page access permissions."
                )

        if isinstance(error, InstagramAccountAccessError):
            return (
                "Instagram account credentials could not be verified. "
                "Reconnect the Instagram account in Accounts."
            )

        if isinstance(error, InstagramApiError):
            if error.code == 190:
                return (
                    "Instagram access token expired or invalid. "
                    "Reconnect the Instagram account."
                )

            if error.code in (10, 200):
                return (
                    "Instagram account permissions are insufficient. "
                    "Check the Instagram publishing permissions."
                )

        return None

    @staticmethod
    def format(result: PublishResult) -> str:
        """Return a safe message for a publishing result."""
        if result.outcome_unknown:
            return (
                "Publication could not be confirmed. "
                "Check the destination account before publishing again "
                "to avoid duplicate posts."
            )

        credential_message = PublishingErrorFormatter.credential_message(
            result
        )

        if credential_message is not None:
            return credential_message

        if result.error_category is ErrorCategory.TRANSIENT:
            return "Connection problem. Check your connection before retrying."

        if result.error_category is ErrorCategory.PERMANENT:
            return "Publishing configuration needs attention."

        return "Publishing failed. Please check the details."