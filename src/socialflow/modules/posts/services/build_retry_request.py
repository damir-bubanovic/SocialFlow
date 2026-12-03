from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.models.publish_request import PublishRequest


class BuildRetryRequest:
    """Build a publishing request containing only eligible failed accounts."""

    @staticmethod
    def execute(
        original_request: PublishRequest,
        results: tuple[PublishResult, ...],
        *,
        facebook_assisted_instagram: bool = False,
    ) -> PublishRequest | None:
        """Return a retry request containing eligible failed accounts."""
        retry_eligible_accounts = {
            result.account
            for result in results
            if result.retry_eligible
        }

        accounts_to_retry = tuple(
            account
            for account in original_request.accounts
            if account in retry_eligible_accounts
        )

        if facebook_assisted_instagram:
            facebook_count = sum(
                account.destination is PublishingDestination.FACEBOOK
                for account in accounts_to_retry
            )

            instagram_dependency_available = (
                facebook_count == 1
                and len(original_request.post.images) == 1
            )

            if not instagram_dependency_available:
                accounts_to_retry = tuple(
                    account
                    for account in accounts_to_retry
                    if account.destination is not PublishingDestination.INSTAGRAM
                )

        if not accounts_to_retry:
            return None

        return PublishRequest(
            post=original_request.post,
            accounts=accounts_to_retry,
        )
