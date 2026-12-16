"""Plan account execution for a publishing operation."""

from dataclasses import dataclass

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.services.publication_dependency_resolver import (
    PublicationDependencyResolver,
)
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)


@dataclass(frozen=True, slots=True)
class PublicationExecutionPlan:
    """Capture account ordering and dependency validation results."""

    execution_accounts: tuple[Account, ...]
    assisted_publishing: bool
    facebook_account: Account | None
    dependency_error: ValueError | None


class PublicationExecutionPlanner:
    """Resolve execution ordering and cross-provider dependencies."""

    @staticmethod
    def plan(
        request: PublishRequest,
        operation_snapshot: PublicationOperationSnapshot,
    ) -> PublicationExecutionPlan:
        """Build a plan without performing remote publication."""
        facebook_account: Account | None = None
        dependency_error: ValueError | None = None

        execution_accounts = tuple(request.accounts)

        assisted_publishing = (
            operation_snapshot.facebook_assisted_instagram
            and any(
                account.destination is PublishingDestination.INSTAGRAM
                for account in request.accounts
            )
        )

        if assisted_publishing:
            try:
                if len(request.post.images) != 1:

                    raise ValueError(
                        "Facebook-assisted Instagram publishing "
                        "requires exactly one image."
                    )

                facebook_account = (
                    PublicationDependencyResolver.resolve_facebook_account(
                        accounts=request.accounts,
                    )
                )

                execution_accounts = (
                    facebook_account,
                    *(
                        account
                        for account in request.accounts
                        if account is not facebook_account
                    ),
                )

            except ValueError as error:
                dependency_error = error

        return PublicationExecutionPlan(
            execution_accounts=execution_accounts,
            assisted_publishing=assisted_publishing,
            facebook_account=facebook_account,
            dependency_error=dependency_error,
        )
