"""Facebook-assisted publication validation tests."""

from pathlib import Path
from unittest.mock import Mock
import pytest
from socialflow.application.time.clock import Clock
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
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
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)


@pytest.mark.parametrize(
    "duplicate_destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
        PublishingDestination.WORDPRESS,
    ],
)
def test_facebook_assisted_publishing_rejects_duplicate_accounts(
    tmp_path: Path,
    duplicate_destination: PublishingDestination,
) -> None:
    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    wordpress = Account(
        name="WordPress Website",
        destination=PublishingDestination.WORDPRESS,
    )

    accounts = (facebook, instagram, wordpress)

    duplicate_account = next(
        account
        for account in accounts
        if account.destination is duplicate_destination
    )

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    publisher_router = Mock(spec=PublisherRouter)
    image_preparation = Mock(spec=ImagePreparationService)

    publication_repository = Mock(spec=PublicationRepository)
    progress = Mock()

    service = PublishPost(
        publisher_router=publisher_router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        publication_repository=publication_repository,
        clock=Mock(spec=Clock),
        facebook_assisted_instagram=True,
    )

    request = PublishRequest(
        post=Post(
            text="Duplicate account protection",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(*accounts, duplicate_account),
    )

    with pytest.raises(
        ValueError,
        match="Duplicate publishing accounts",
    ):
        service.execute(
            request,
            on_progress=progress,
        )

    publisher_router.publisher_for_account.assert_not_called()
    publisher_router.publisher_for_account_with_context.assert_not_called()

    image_preparation.prepare_all.assert_not_called()
    image_preparation.cleanup.assert_not_called()

    publication_repository.add.assert_not_called()
    progress.assert_not_called()


@pytest.mark.parametrize(
    ("facebook_count", "image_count", "expected_error"),
    [
        (0, 1, "Facebook account is required"),
        (2, 1, "Multiple Facebook accounts"),
        (1, 0, "requires exactly one image"),
        (1, 2, "requires exactly one image"),
        (1, 3, "requires exactly one image"),
    ],
)
def test_facebook_assisted_publishing_rejects_invalid_dependencies(
    tmp_path: Path,
    facebook_count: int,
    image_count: int,
    expected_error: str,
) -> None:
    instagram = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    wordpress = Account(
        name="WordPress Website",
        destination=PublishingDestination.WORDPRESS,
    )

    facebook_accounts = tuple(
        Account(
            name=f"Facebook Page {index + 1}",
            destination=PublishingDestination.FACEBOOK,
        )
        for index in range(facebook_count)
    )

    source_attachments = []

    for index in range(image_count):
        source_path = tmp_path / f"source-{index}.jpg"
        source_path.write_bytes(b"source-image")

        source_attachments.append(
            ImageAttachment(path=source_path)
        )

    facebook_publisher = Mock(spec=Publisher)
    wordpress_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = None
    wordpress_publisher.publish.return_value = None

    regular_instagram_factory = Mock()
    context_factory = Mock()

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
            PublishingDestination.WORDPRESS: wordpress_publisher,
        },
        account_factories={
            PublishingDestination.INSTAGRAM: regular_instagram_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
    )

    image_preparation = Mock(spec=ImagePreparationService)

    def prepare_images(
            *,
            attachments,
            destination,
            output_directory,
    ):
        assert destination is not PublishingDestination.INSTAGRAM
        assert output_directory == tmp_path / str(destination)

        return tuple(
            PreparedImage(
                source=attachment,
                destination=destination,
                path=output_directory / f"prepared-{index}.jpg",
            )
            for index, attachment in enumerate(attachments)
        )

    image_preparation.prepare_all.side_effect = prepare_images

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        facebook_assisted_instagram=True,
    )

    accounts = (
        instagram,
        wordpress,
        *facebook_accounts,
    )

    request = PublishRequest(
        post=Post(
            text="Invalid dependency regression",
            language=Language.ENGLISH,
            images=tuple(source_attachments),
        ),
        accounts=accounts,
    )

    progress = Mock()

    results = service.execute(
        request,
        on_progress=progress,
    )

    assert len(results) == len(accounts)

    assert tuple(
        result.account for result in results
    ) == accounts

    instagram_result = results[0]

    assert instagram_result.succeeded is False
    assert isinstance(instagram_result.error, ValueError)
    assert expected_error in str(instagram_result.error)

    assert all(
        result.succeeded
        for result in results[1:]
    )

    regular_instagram_factory.assert_not_called()
    context_factory.assert_not_called()

    wordpress_publisher.publish.assert_called_once()

    assert (
        facebook_publisher.publish.call_count
        == facebook_count
    )

    expected_preparations = (
        facebook_count + 1
        if image_count
        else 0
    )

    assert (
        image_preparation.prepare_all.call_count
        == expected_preparations
    )

    assert (
        image_preparation.cleanup.call_count
        == expected_preparations
    )

    assert progress.call_count == len(accounts)


@pytest.mark.parametrize("include_facebook", [False, True])
@pytest.mark.parametrize(
    "dynamic_configuration",
    [False, True],
)
def test_disabled_facebook_assisted_mode_preserves_regular_publishing(
    tmp_path: Path,
    include_facebook: bool,
    dynamic_configuration: bool,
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

    instagram_publisher = Mock(spec=Publisher)
    facebook_publisher = Mock(spec=Publisher)

    instagram_publisher.publish.return_value = None

    facebook_publisher.publish.return_value = (
        FacebookPhotoPublicationReceipt(
            account_id=facebook.id,
            page_id="123456789",
            photo_id="987654321",
        )
    )

    regular_instagram_factory = Mock(
        return_value=instagram_publisher,
    )

    context_factory = Mock(
        return_value=instagram_publisher,
    )

    execution = Mock()

    execution.attach_mock(
        instagram_publisher.publish,
        "publish_instagram",
    )

    execution.attach_mock(
        facebook_publisher.publish,
        "publish_facebook",
    )

    router = PublisherRouter(
        publishers={
            PublishingDestination.FACEBOOK: facebook_publisher,
        },
        account_factories={
            PublishingDestination.INSTAGRAM: regular_instagram_factory,
        },
        context_factories={
            PublishingDestination.INSTAGRAM: context_factory,
        },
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

    configuration_provider = Mock(return_value=False)

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        facebook_assisted_instagram=(
            configuration_provider
            if dynamic_configuration
            else False
        ),
    )

    accounts = (
        (instagram, facebook)
        if include_facebook
        else (instagram,)
    )

    request = PublishRequest(
        post=Post(
            text="Disabled Facebook-assisted mode regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=accounts,
    )

    progress = Mock()

    results = service.execute(
        request,
        on_progress=progress,
    )

    assert len(results) == len(accounts)

    assert all(
        result.succeeded
        for result in results
    )

    assert tuple(
        result.account for result in results
    ) == accounts

    regular_instagram_factory.assert_called_once_with(
        instagram,
    )

    context_factory.assert_not_called()
    instagram_publisher.publish.assert_called_once()

    expected_execution = ["publish_instagram"]

    if include_facebook:
        facebook_publisher.publish.assert_called_once()
        expected_execution.append("publish_facebook")
    else:
        facebook_publisher.publish.assert_not_called()

    assert [
        entry[0]
        for entry in execution.mock_calls
    ] == expected_execution

    assert (
        image_preparation.prepare_all.call_count
        == len(accounts)
    )

    assert (
        image_preparation.cleanup.call_count
        == len(accounts)
    )

    assert progress.call_count == len(accounts)

    assert tuple(
        entry.args[0].account
        for entry in progress.call_args_list
    ) == accounts



    if not dynamic_configuration:
        configuration_provider.assert_not_called()
        return

    configuration_provider.assert_called_once_with()

    # Enable Facebook-assisted publishing for the next operation.
    configuration_provider.return_value = True

    execution.reset_mock()
    regular_instagram_factory.reset_mock()
    context_factory.reset_mock()
    image_preparation.reset_mock()
    progress.reset_mock()

    assisted_results = service.execute(
        request,
        on_progress=progress,
    )

    assert configuration_provider.call_count == 2

    assert tuple(
        result.account
        for result in assisted_results
    ) == accounts

    regular_instagram_factory.assert_not_called()

    if include_facebook:
        assert all(
            result.succeeded
            for result in assisted_results
        )

        context_factory.assert_called_once()

        assert [
            entry[0]
            for entry in execution.mock_calls
        ] == [
            "publish_facebook",
            "publish_instagram",
        ]

        context = context_factory.call_args.args[1]

        assert isinstance(
            context,
            FacebookAssistedPublicationContext,
        )

        assert context.facebook_account is facebook
        assert context.receipt is (
            facebook_publisher.publish.return_value
        )

        assert image_preparation.prepare_all.call_count == 2
        assert image_preparation.cleanup.call_count == 2

    else:
        assert not assisted_results[0].succeeded

        assert "Facebook account is required" in str(
            assisted_results[0].error
        )

        context_factory.assert_not_called()
        instagram_publisher.publish.assert_not_called()
        facebook_publisher.publish.assert_not_called()
        image_preparation.prepare_all.assert_not_called()
        image_preparation.cleanup.assert_not_called()

    assert progress.call_count == len(accounts)
