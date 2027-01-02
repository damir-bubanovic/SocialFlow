import logging
from pathlib import Path
from collections.abc import Callable

from socialflow.modules.posts.services.account_publication_executor import (
    AccountPublicationExecutor,
)

from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
)
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.application.time.clock import Clock
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.modules.posts.services.publication_execution_planner import (
    PublicationExecutionPlanner,
)
from socialflow.modules.posts.services.publication_receipt_tracker import (
    PublicationReceiptTracker,
)
from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)

logger = logging.getLogger(__name__)


class PublishPost:
    """Application service for publishing a post."""

    def __init__(
        self,
        publisher_router: PublisherRouter,
        publication_id_generator: PublicationIdGenerator,
        image_preparation_service: ImagePreparationService | None = None,
        image_output_directory: Path | None = None,
        publication_repository: PublicationRepository | None = None,
        clock: Clock | None = None,
        facebook_assisted_instagram: bool | Callable[[], bool] = False,
        operation_router_factory: Callable[[], PublisherRouter] | None = None,
        operation_snapshot_factory: (
                Callable[[], PublicationOperationSnapshot] | None
        ) = None,
    ) -> None:
        self._publisher_router = publisher_router
        self._publication_id_generator = publication_id_generator
        self._image_preparation_service = image_preparation_service
        self._image_output_directory = image_output_directory
        self._publication_repository = publication_repository
        self._clock = clock
        self._facebook_assisted_instagram = facebook_assisted_instagram
        self._operation_router_factory = operation_router_factory
        self._operation_snapshot_factory = operation_snapshot_factory

    def is_facebook_assisted_instagram_enabled(self) -> bool:
        """Resolve the current Facebook-assisted publishing configuration."""
        configuration = self._facebook_assisted_instagram

        if callable(configuration):
            return configuration()

        return configuration

    def _resolve_operation_snapshot(
        self,
    ) -> PublicationOperationSnapshot:
        """Resolve routing and dependency configuration once per operation."""

        if self._operation_snapshot_factory is not None:
            return self._operation_snapshot_factory()

        operation_router = (
            self._operation_router_factory()
            if self._operation_router_factory is not None
            else self._publisher_router
        )

        return PublicationOperationSnapshot(
            publisher_router=operation_router,
            facebook_assisted_instagram=(
                self.is_facebook_assisted_instagram_enabled()
            ),
        )

    def execute(
        self,
        request: PublishRequest,
        on_progress: Callable[[PublishResult], None] | None = None,
    ) -> tuple[PublishResult, ...]:
        """Publish the post and return one result for every account."""
        if not request.post.has_content():
            raise EmptyPostError("Cannot publish a post without content.")

        if request.post.images and (
            self._image_preparation_service is None
            or self._image_output_directory is None
        ):
            raise ImagePreparationNotConfiguredError(
                "Image preparation must be configured before publishing images."
            )

        account_ids = [
            account.id
            for account in request.accounts
        ]

        if len(account_ids) != len(set(account_ids)):
            raise ValueError(
                "Duplicate publishing accounts are not allowed."
            )

        operation_snapshot = self._resolve_operation_snapshot()
        operation_router = operation_snapshot.publisher_router

        results: list[PublishResult] = []
        receipt_tracker = PublicationReceiptTracker()

        execution_plan = PublicationExecutionPlanner.plan(
            request=request,
            operation_snapshot=operation_snapshot,
        )

        execution_accounts = execution_plan.execution_accounts
        assisted_publishing = execution_plan.assisted_publishing
        facebook_account = execution_plan.facebook_account
        dependency_error = execution_plan.dependency_error

        for account in execution_accounts:
            executor = AccountPublicationExecutor(
                image_preparation_service=self._image_preparation_service,
                image_output_directory=self._image_output_directory,
                publication_repository=self._publication_repository,
                publication_id_generator=self._publication_id_generator,
                clock=self._clock,
            )

            results.append(
                executor.execute(
                    account=account,
                    request=request,
                    operation_router=operation_router,
                    assisted_publishing=assisted_publishing,
                    facebook_account=facebook_account,
                    dependency_error=dependency_error,
                    receipt_tracker=receipt_tracker,
                    logger=logger,
                )
            )

            if on_progress is not None:
                try:
                    on_progress(results[-1])
                except Exception as error:
                    logger.warning(
                        "Progress callback failed for destination %s: %s",
                        account.destination,
                        DiagnosticFormatter.format(error),
                    )

        if assisted_publishing and facebook_account is not None:
            results_by_account = {
                result.account.id: result
                for result in results
            }

            return tuple(
                results_by_account[account.id]
                for account in request.accounts
            )

        return tuple(results)
