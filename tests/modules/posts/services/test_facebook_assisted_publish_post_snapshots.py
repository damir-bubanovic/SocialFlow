"""Facebook-assisted publication snapshots tests."""

from pathlib import Path
from unittest.mock import Mock
import pytest
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.services.image_preparation_service import (
    ImagePreparationService,
)
from socialflow.modules.posts.services.prepared_image import PreparedImage
from socialflow.modules.posts.services.publication_id_generator import (
    PublicationIdGenerator,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)


def test_publish_post_uses_operation_scoped_router() -> None:
    account = Account(
        name="WordPress Account",
        destination=PublishingDestination.WORDPRESS,
    )

    original_publisher = Mock(spec=Publisher)
    first_publisher = Mock(spec=Publisher)
    second_publisher = Mock(spec=Publisher)

    original_router = PublisherRouter(
        publishers={
            PublishingDestination.WORDPRESS: original_publisher,
        },
    )

    first_router = original_router.snapshot(
        account_factories={
            PublishingDestination.WORDPRESS: Mock(
                return_value=first_publisher,
            ),
        },
    )

    second_router = original_router.snapshot(
        account_factories={
            PublishingDestination.WORDPRESS: Mock(
                return_value=second_publisher,
            ),
        },
    )

    operation_router_factory = Mock(
        side_effect=[
            first_router,
            second_router,
        ],
    )

    service = PublishPost(
        publisher_router=original_router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        operation_router_factory=operation_router_factory,
    )

    request = PublishRequest(
        post=Post(
            text="Operation-scoped router regression",
            language=Language.ENGLISH,
        ),
        accounts=(account,),
    )

    first_results = service.execute(request)

    assert len(first_results) == 1
    assert first_results[0].succeeded

    operation_router_factory.assert_called_once_with()

    first_publisher.publish.assert_called_once()
    second_publisher.publish.assert_not_called()
    original_publisher.publish.assert_not_called()

    second_results = service.execute(request)

    assert len(second_results) == 1
    assert second_results[0].succeeded

    assert operation_router_factory.call_count == 2

    first_publisher.publish.assert_called_once()
    second_publisher.publish.assert_called_once()
    original_publisher.publish.assert_not_called()

    assert original_router.publisher_for_account(
        account,
    ) is original_publisher


@pytest.mark.parametrize("assisted_mode", [False, True])
def test_publish_post_uses_unified_operation_snapshot(
    tmp_path: Path,
    assisted_mode: bool,
) -> None:
    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    instagram_publisher.publish.return_value = None

    regular_factory = Mock(
        return_value=instagram_publisher,
    )

    context_factory = Mock(
        return_value=instagram_publisher,
    )

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.INSTAGRAM: regular_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    original_router = Mock(spec=PublisherRouter)

    legacy_configuration_provider = Mock(
        return_value=not assisted_mode,
    )

    legacy_router_factory = Mock(
        return_value=original_router,
    )

    snapshot_factory = Mock(
        return_value=PublicationOperationSnapshot(
            publisher_router=router,
            facebook_assisted_instagram=assisted_mode,
        ),
    )

    image_preparation = Mock(spec=ImagePreparationService)

    def prepare_images(
        *,
        attachments,
        destination,
        output_directory,
    ):
        assert attachments == (attachment,)
        assert output_directory == tmp_path / str(destination)

        return (
            PreparedImage(
                source=attachment,
                destination=destination,
                path=output_directory / "prepared.jpg",
            ),
        )

    image_preparation.prepare_all.side_effect = prepare_images

    service = PublishPost(
        publisher_router=original_router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        facebook_assisted_instagram=legacy_configuration_provider,
        operation_router_factory=legacy_router_factory,
        operation_snapshot_factory=snapshot_factory,
    )

    request = PublishRequest(
        post=Post(
            text="Unified operation snapshot regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, facebook),
    )

    progress = Mock()

    results = service.execute(
        request,
        on_progress=progress,
    )

    assert len(results) == 2

    assert all(
        result.succeeded
        for result in results
    )

    assert tuple(
        result.account
        for result in results
    ) == request.accounts

    snapshot_factory.assert_called_once_with()

    legacy_configuration_provider.assert_not_called()
    legacy_router_factory.assert_not_called()

    original_router.publisher_for_account.assert_not_called()
    original_router.publisher_for_account_with_context.assert_not_called()

    facebook_publisher.publish.assert_called_once()
    instagram_publisher.publish.assert_called_once()

    if assisted_mode:
        regular_factory.assert_not_called()
        context_factory.assert_called_once()

        account, context = context_factory.call_args.args

        assert account is instagram

        assert isinstance(
            context,
            FacebookAssistedPublicationContext,
        )

        assert context.facebook_account is facebook
        assert context.receipt is receipt

        expected_order = (facebook, instagram)

    else:
        regular_factory.assert_called_once_with(instagram)
        context_factory.assert_not_called()

        expected_order = (instagram, facebook)

    assert tuple(
        entry.args[0].account
        for entry in progress.call_args_list
    ) == expected_order

    assert image_preparation.prepare_all.call_count == 2
    assert image_preparation.cleanup.call_count == 2


def test_unified_operation_snapshot_lifecycle(
    tmp_path: Path,
) -> None:
    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    facebook_publisher = Mock(spec=Publisher)
    regular_instagram_publisher = Mock(spec=Publisher)
    assisted_instagram_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt

    regular_instagram_publisher.publish.return_value = None
    assisted_instagram_publisher.publish.return_value = None

    regular_factory = Mock(
        return_value=regular_instagram_publisher,
    )

    context_factory = Mock(
        return_value=assisted_instagram_publisher,
    )

    unexpected_regular_factory = Mock(
        side_effect=AssertionError(
            "Unexpected regular Instagram routing."
        ),
    )

    unexpected_context_factory = Mock(
        side_effect=AssertionError(
            "Unexpected context-aware Instagram routing."
        ),
    )

    original_router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
    )

    regular_router = original_router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: regular_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: (
                unexpected_context_factory
            ),
        },
    )

    assisted_router = original_router.snapshot(
        account_factories={
            PublishingDestination.INSTAGRAM: (
                unexpected_regular_factory
            ),
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    regular_snapshot = PublicationOperationSnapshot(
        publisher_router=regular_router,
        facebook_assisted_instagram=False,
    )

    assisted_snapshot = PublicationOperationSnapshot(
        publisher_router=assisted_router,
        facebook_assisted_instagram=True,
    )

    snapshot_factory = Mock(
        return_value=assisted_snapshot,
    )

    image_preparation = Mock(spec=ImagePreparationService)

    def prepare_images(
        *,
        attachments,
        destination,
        output_directory,
    ):
        assert attachments == (attachment,)
        assert output_directory == tmp_path / str(destination)

        return (
            PreparedImage(
                source=attachment,
                destination=destination,
                path=output_directory / "prepared.jpg",
            ),
        )

    image_preparation.prepare_all.side_effect = prepare_images

    service = PublishPost(
        publisher_router=original_router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        operation_snapshot_factory=snapshot_factory,
    )

    request = PublishRequest(
        post=Post(
            text="Operation snapshot lifecycle regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, facebook),
    )

    progress = Mock()

    def change_configuration(result) -> None:
        progress(result)

        if result.account is facebook:
            snapshot_factory.return_value = regular_snapshot

    first_results = service.execute(
        request,
        on_progress=change_configuration,
    )

    assert all(
        result.succeeded
        for result in first_results
    )

    assert tuple(
        result.account
        for result in first_results
    ) == request.accounts

    snapshot_factory.assert_called_once_with()

    facebook_publisher.publish.assert_called_once()
    assisted_instagram_publisher.publish.assert_called_once()
    regular_instagram_publisher.publish.assert_not_called()

    context_factory.assert_called_once()
    regular_factory.assert_not_called()

    assert tuple(
        entry.args[0].account
        for entry in progress.call_args_list
    ) == (facebook, instagram)

    progress.reset_mock()

    second_results = service.execute(
        request,
        on_progress=progress,
    )

    assert all(
        result.succeeded
        for result in second_results
    )

    assert tuple(
        result.account
        for result in second_results
    ) == request.accounts

    assert snapshot_factory.call_count == 2

    assert facebook_publisher.publish.call_count == 2

    assisted_instagram_publisher.publish.assert_called_once()
    regular_instagram_publisher.publish.assert_called_once()

    context_factory.assert_called_once()
    regular_factory.assert_called_once_with(instagram)

    unexpected_regular_factory.assert_not_called()
    unexpected_context_factory.assert_not_called()

    assert tuple(
        entry.args[0].account
        for entry in progress.call_args_list
    ) == (instagram, facebook)

    assert image_preparation.prepare_all.call_count == 4
    assert image_preparation.cleanup.call_count == 4
