"""Execute publication for one account."""

import logging
from pathlib import Path

from socialflow.application.time.clock import Clock
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)
from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publication_history_recorder import (
    PublicationHistoryRecorder,
)
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.modules.posts.services.publication_receipt_tracker import (
    PublicationReceiptTracker,
)
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.publishing_diagnostic_formatter import (
    PublishingDiagnosticFormatter,
)
from socialflow.infrastructure.diagnostic_formatter import (
    DiagnosticFormatter,
)


class AccountPublicationExecutor:
    """Manage the publication lifecycle for a single account."""

    def __init__(
        self,
        *,
        image_preparation_service: ImagePreparationService | None,
        image_output_directory: Path | None,
        publication_repository: PublicationRepository | None,
        publication_id_generator: PublicationIdGenerator,
        clock: Clock | None,
    ) -> None:
        self._image_preparation_service = image_preparation_service
        self._image_output_directory = image_output_directory
        self._publication_repository = publication_repository
        self._publication_id_generator = publication_id_generator
        self._clock = clock

    def execute(
        self,
        *,
        account: Account,
        request: PublishRequest,
        operation_router: PublisherRouter,
        assisted_publishing: bool,
        facebook_account: Account | None,
        dependency_error: ValueError | None,
        receipt_tracker: PublicationReceiptTracker,
        logger: logging.Logger,
    ) -> PublishResult:
        """Publish, record history and clean up for one account."""
        result: PublishResult | None = None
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


            persistence_error = PublicationHistoryRecorder.record(
                account=account,
                post=request.post,
                publication_repository=self._publication_repository,
                publication_id_generator=self._publication_id_generator,
                clock=self._clock,
                logger=logger,
            )

            result = PublishResult(
                account=account,
                succeeded=True,
                persistence_error=persistence_error,
            )


        except Exception as error:
            logger.error(
                "Publishing failed for destination %s: %s",
                account.destination,
                PublishingDiagnosticFormatter.format(error),
            )

            result = PublishResult(
                account=account,
                succeeded=False,
                error=error,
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
                    logger.error(
                        "Failed to clean up prepared images "
                        "for destination %s: %s",
                        account.destination,
                        DiagnosticFormatter.format(cleanup_error),
                    )

                    if result is not None:
                        previous_result = result

                        result = PublishResult(
                            account=previous_result.account,
                            succeeded=previous_result.succeeded,
                            error=previous_result.error,
                            cleanup_error=cleanup_error,
                            persistence_error=previous_result.persistence_error,
                        )

        assert result is not None
        return result
