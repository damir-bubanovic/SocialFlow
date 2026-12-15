"""Composition of image preparation and post publishing."""

from collections.abc import Callable

from socialflow.modules.posts.services.default_image_profiles import DEFAULT_IMAGE_PROFILES
from socialflow.modules.posts.services.image_preparation_service import ImagePreparationService
from socialflow.modules.posts.services.image_profile_provider import ImageProfileProvider
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.repositories.json_publication_repository import JsonPublicationRepository
from socialflow.modules.posts.services.uuid_publication_id_generator import UuidPublicationIdGenerator
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.time.system_clock import SystemClock
from socialflow.modules.posts.services.publication_operation_snapshot import PublicationOperationSnapshot


def build_publish_post(
    *,
    paths: AppPaths,
    publisher_router: PublisherRouter,
    publication_repository: JsonPublicationRepository,
    clock: SystemClock,
    facebook_assisted_instagram: Callable[[], bool],
    create_publication_operation_snapshot: (
        Callable[[], PublicationOperationSnapshot]
    ),
) -> PublishPost:
    """Construct image preparation and post publishing services."""
    # Image preparation services.
    image_profile_provider = ImageProfileProvider(
        profiles=DEFAULT_IMAGE_PROFILES,
    )

    image_preparation_service = ImagePreparationService(
        profile_provider=image_profile_provider,
    )

    publish_post = PublishPost(
        publisher_router=publisher_router,
        publication_id_generator=UuidPublicationIdGenerator(),
        image_preparation_service=image_preparation_service,
        image_output_directory=paths.prepared_images_directory,
        publication_repository=publication_repository,
        clock=clock,
        facebook_assisted_instagram=(
            facebook_assisted_instagram
        ),
        operation_snapshot_factory=(
            create_publication_operation_snapshot
        ),
    )

    return publish_post
