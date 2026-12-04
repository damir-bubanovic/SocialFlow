import logging
from pathlib import Path
from collections.abc import Callable

from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.errors import (
    EmptyPostError,
    ImagePreparationNotConfiguredError,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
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
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)
from socialflow.modules.posts.services.publication_dependency_resolver import (
    PublicationDependencyResolver,
)
from socialflow.modules.posts.services.publication_receipt_tracker import (
    PublicationReceiptTracker,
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

        for account in execution_accounts:
            result_index = len(results)
            prepared_images = ()

            try:
                is_assisted_instagram = (
                    assisted_publishing
                    and account.destination
                    is PublishingDestination.INSTAGRAM
                )

                facebook_receipt: FacebookPhotoPublicationReceipt | None = None

                if is_assisted_instagram:
                    if dependency_error is not None:
                        raise dependency_error

                    if facebook_account is None:
                        raise ValueError(
                            "A Facebook publishing dependency is required."
                        )

                    facebook_receipt = (
                        receipt_tracker.get_facebook_receipt(
                            facebook_account.id,
                        )
                    )

                    if facebook_receipt is None:
                        raise ValueError(
                            "The required Facebook photo was not published."
                        )

                if request.post.images:

                    destination_directory = (
                        self._image_output_directory
                        / str(account.destination)
                    )

                    prepared_images = (
                        self._image_preparation_service.prepare_all(
                            attachments=request.post.images,
                            destination=account.destination,
                            output_directory=destination_directory,
                        )
                    )

                prepared_post = PreparedPost(
                    source=request.post,
                    images=prepared_images,
                )


                if is_assisted_instagram:
                    if (
                        facebook_account is None
                        or facebook_receipt is None
                        or len(prepared_images) != 1
                    ):
                        raise ValueError(
                            "Facebook-assisted publication context "
                            "is incomplete."
                        )

                    context = FacebookAssistedPublicationContext(
                        facebook_account=facebook_account,
                        receipt=facebook_receipt,
                        image_path=prepared_images[0].path,
                    )

                    publisher = (
                        operation_router.publisher_for_account_with_context(
                            account=account,
                            context=context,
                        )
                    )

                else:
                    publisher = operation_router.publisher_for_account(
                        account,
                    )

                receipt = publisher.publish(prepared_post)

                if (
                    assisted_publishing
                    and account is facebook_account
                    and isinstance(
                        receipt,
                        FacebookPhotoPublicationReceipt,
                    )
                    and receipt.account_id == account.id
                ):
                    receipt_tracker.record_facebook_receipt(receipt)


                persistence_error: Exception | None = None

                if (
                    self._publication_repository is not None
                    and self._clock is not None
                ):
                    try:
                        self._publication_repository.add(
                            Publication(
                                id=self._publication_id_generator.generate(),
                                account=account,
                                post=request.post,
                                published_at=self._clock.now(),
                            )
                        )
                    except Exception as error:
                        persistence_error = error

                        logger.error(
                            "Publication history persistence failed "
                            "for account %s (%s): %s",
                            account.name,
                            account.destination,
                            type(error).__name__,
                        )

                results.append(
                    PublishResult(
                        account=account,
                        succeeded=True,
                        persistence_error=persistence_error,
                    )
                )

            except Exception as error:
                logger.error(
                    "Publishing failed for account %s (%s): %s",
                    account.name,
                    account.destination,
                    type(error).__name__,
                )
                results.append(
                    PublishResult(
                        account=account,
                        succeeded=False,
                        error=error,
                    )
                )

            finally:
                if (
                    prepared_images
                    and self._image_preparation_service is not None
                ):
                    try:
                        self._image_preparation_service.cleanup(
                            prepared_images
                        )
                    # noinspection PyBroadException
                    except Exception as cleanup_error:
                        logger.exception(
                            "Failed to clean up prepared images for account %s",
                            account.name,
                        )

                        if len(results) > result_index:
                            previous_result = results[result_index]

                            results[result_index] = PublishResult(
                                account=previous_result.account,
                                succeeded=previous_result.succeeded,
                                error=previous_result.error,
                                cleanup_error=cleanup_error,
                                persistence_error=previous_result.persistence_error,
                            )

            if on_progress is not None:
                try:
                    on_progress(results[-1])
                except Exception as error:
                    logger.warning(
                        "Progress callback failed for account %s (%s): %s",
                        account.name,
                        account.destination,
                        type(error).__name__,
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
