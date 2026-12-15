"""Composition of publisher routing and operation snapshots."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.facebook_assisted_publication_context import FacebookAssistedPublicationContext
from socialflow.modules.posts.services.unconfigured_publisher import UnconfiguredPublisher
from socialflow.modules.wordpress.api.urllib_wordpress_tag_client import UrllibWordPressTagClient
from socialflow.core.destination import PublishingDestination
from socialflow.application.credentials.revision_tracking_credential_store import RevisionTrackingCredentialStore
from socialflow.modules.wordpress.adapters.wordpress_publisher import WordPressPublisher
from socialflow.modules.wordpress.api.urllib_wordpress_post_client import UrllibWordPressPostClient
from socialflow.modules.instagram.services.instagram_image_provider_config import InstagramImageProviderConfig
from socialflow.modules.instagram.services.instagram_image_url_provider import InstagramImageUrlProvider
from socialflow.modules.instagram.adapters.instagram_publisher import InstagramPublisher
from socialflow.modules.instagram.services.instagram_publishing_service import InstagramPublishingService
from socialflow.modules.instagram.services.instagram_image_provider_factory import InstagramImageProviderFactory
from socialflow.modules.facebook.adapters.facebook_publisher import FacebookPublisher
from socialflow.modules.facebook.services.facebook_publishing_service import FacebookPublishingService
from socialflow.modules.posts.services.publication_operation_snapshot import PublicationOperationSnapshot


class InstagramImageProviderResolver(Protocol):
    """Resolve the current or captured image provider."""

    def __call__(
        self,
        *,
        config: InstagramImageProviderConfig | None = None,
        factory: InstagramImageProviderFactory | None = None,
    ) -> InstagramImageUrlProvider | None: ...


@dataclass(frozen=True, slots=True)
class PublishingComposition:
    """Publisher routing and operation snapshot dependencies."""

    publisher_router: PublisherRouter
    create_publication_operation_snapshot: Callable[[], PublicationOperationSnapshot]


def build_publishing_composition(
    *,
    publisher: UnconfiguredPublisher,
    credential_store: RevisionTrackingCredentialStore,
    facebook_publishing_service: FacebookPublishingService,
    instagram_publishing_service: InstagramPublishingService,
    wordpress_post_client: UrllibWordPressPostClient,
    wordpress_tag_client: UrllibWordPressTagClient,
    get_instagram_config: Callable[[], InstagramImageProviderConfig],
    get_instagram_factory: Callable[[], InstagramImageProviderFactory],
    resolve_instagram_image_provider: InstagramImageProviderResolver,
) -> PublishingComposition:
    """Construct routing and capture per-operation configuration."""
    def create_context_instagram_publisher(
            account: Account,
            context: object,
            *,
            config: InstagramImageProviderConfig | None = None,
            factory: InstagramImageProviderFactory | None = None,
    ) -> InstagramPublisher:
        """Create an Instagram publisher for a Facebook publication."""

        if not isinstance(
            context,
            FacebookAssistedPublicationContext,
        ):
            raise ValueError(
                "Invalid Facebook-assisted publication context."
            )

        if config is None:
            config = get_instagram_config()

        if factory is None:
            factory = get_instagram_factory()

        image_url_provider = (
            factory.create_for_publication(
                config=config,
                account=context.facebook_account,
                receipt=context.receipt,
                credential_store=credential_store,
                publishing_service=facebook_publishing_service,
                image_path=context.image_path,
            )
        )

        return InstagramPublisher(
            account=account,
            credential_store=credential_store,
            publishing_service=instagram_publishing_service,
            image_url_provider=image_url_provider,
        )

    publisher_router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: publisher,
            PublishingDestination.INSTAGRAM: publisher,
            PublishingDestination.WORDPRESS: publisher,
        },
        account_factories={
            PublishingDestination.FACEBOOK: (
                lambda account: FacebookPublisher(
                    account=account,
                    credential_store=credential_store,
                    publishing_service=facebook_publishing_service,
                )
            ),
            PublishingDestination.INSTAGRAM: (
                lambda account: InstagramPublisher(
                    account=account,
                    credential_store=credential_store,
                    publishing_service=instagram_publishing_service,
                    image_url_provider=(
                        resolve_instagram_image_provider()
                    ),
                )
            ),
            PublishingDestination.WORDPRESS: (
                lambda account: WordPressPublisher(
                    account=account,
                    credential_store=credential_store,
                    post_client=wordpress_post_client,
                    tag_client=wordpress_tag_client,
                )
            ),
        },
        context_factories={
            PublishingDestination.INSTAGRAM: (
                create_context_instagram_publisher
            ),
        },
    )


    def create_publication_operation_snapshot(
    ) -> PublicationOperationSnapshot:
        """Capture Instagram publishing configuration for one operation."""

        config = get_instagram_config()
        factory = get_instagram_factory()

        def create_regular_publisher(
            account: Account,
        ) -> InstagramPublisher:
            return InstagramPublisher(
                account=account,
                credential_store=credential_store,
                publishing_service=instagram_publishing_service,
                image_url_provider=(
                    resolve_instagram_image_provider(
                        config=config,
                        factory=factory,
                    )
                ),
            )

        def create_context_publisher(
            account: Account,
            context: object,
        ) -> InstagramPublisher:
            return create_context_instagram_publisher(
                account=account,
                context=context,
                config=config,
                factory=factory,
            )

        operation_router = publisher_router.snapshot(
            account_factories={
                PublishingDestination.INSTAGRAM: (
                    create_regular_publisher
                ),
            },
            context_factories={
                PublishingDestination.INSTAGRAM: (
                    create_context_publisher
                ),
            },
        )

        return PublicationOperationSnapshot(
            publisher_router=operation_router,
            facebook_assisted_instagram=(
                config.requires_publication_context()
            ),
        )

    return PublishingComposition(
        publisher_router=publisher_router,
        create_publication_operation_snapshot=(
            create_publication_operation_snapshot
        ),
    )
