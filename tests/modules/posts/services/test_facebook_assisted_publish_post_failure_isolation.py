"""Facebook-assisted publication failure isolation tests."""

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
from socialflow.modules.instagram.services.facebook_backed_instagram_image_url_provider import (
    FacebookBackedInstagramImageUrlProvider,
)
from socialflow.modules.posts.services.build_retry_request import (
    BuildRetryRequest,
)
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.posts.services.publish_post import PublishPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.publisher_router import PublisherRouter


@pytest.mark.parametrize(
    "failure_mode",
    [
        "facebook_failure",
        "instagram_failure",
        "missing_receipt",
        "invalid_receipt",
        "wrong_account_receipt",
        "success",
    ],
)
def test_facebook_assisted_publishing_failure_isolation(
    tmp_path: Path,
    failure_mode: str,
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

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)
    wordpress_publisher = Mock(spec=Publisher)

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    facebook_publisher.publish.return_value = receipt
    instagram_publisher.publish.return_value = None
    wordpress_publisher.publish.return_value = None

    facebook_error = RuntimeError("Facebook publishing failed.")
    instagram_error = RuntimeError("Instagram publishing failed.")

    if failure_mode == "facebook_failure":
        facebook_publisher.publish.side_effect = facebook_error

    elif failure_mode == "instagram_failure":
        instagram_publisher.publish.side_effect = instagram_error

    elif failure_mode == "missing_receipt":
        facebook_publisher.publish.return_value = None

    elif failure_mode == "invalid_receipt":
        facebook_publisher.publish.return_value = object()

    elif failure_mode == "wrong_account_receipt":
        facebook_publisher.publish.return_value = (
            FacebookPhotoPublicationReceipt(
                account_id=wordpress.id,
                page_id="123456789",
                photo_id="987654321",
            )
        )

    context_factory = Mock(
        return_value=instagram_publisher,
    )

    regular_instagram_factory = Mock()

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
        publisher_router=router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        facebook_assisted_instagram=True,
    )

    accounts = (instagram, wordpress, facebook)

    request = PublishRequest(
        post=Post(
            text="Failure isolation test",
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

    assert len(results) == 3

    assert tuple(
        result.account for result in results
    ) == accounts

    instagram_result, wordpress_result, facebook_result = results

    assert wordpress_result.succeeded is True
    assert wordpress_result.error is None

    wordpress_publisher.publish.assert_called_once()
    facebook_publisher.publish.assert_called_once()
    regular_instagram_factory.assert_not_called()

    if failure_mode == "facebook_failure":
        assert facebook_result.succeeded is False
        assert facebook_result.error is facebook_error

    else:
        assert facebook_result.succeeded is True
        assert facebook_result.error is None

    if failure_mode in (
        "facebook_failure",
        "missing_receipt",
        "invalid_receipt",
        "wrong_account_receipt",
    ):
        assert instagram_result.succeeded is False
        assert isinstance(instagram_result.error, ValueError)

        assert (
            "The required Facebook photo was not published."
            in str(instagram_result.error)
        )

        context_factory.assert_not_called()
        instagram_publisher.publish.assert_not_called()

        assert image_preparation.prepare_all.call_count == 2
        assert image_preparation.cleanup.call_count == 2

    else:
        context_factory.assert_called_once()
        instagram_publisher.publish.assert_called_once()

        assert image_preparation.prepare_all.call_count == 3
        assert image_preparation.cleanup.call_count == 3

        if failure_mode == "instagram_failure":
            assert instagram_result.succeeded is False
            assert instagram_result.error is instagram_error

        else:
            assert instagram_result.succeeded is True
            assert instagram_result.error is None

    assert progress.call_count == 3

    assert [
        entry.args[0].account
        for entry in progress.call_args_list
    ] == [
        facebook,
        instagram,
        wordpress,
    ]


@pytest.mark.parametrize(
    "failure_destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_facebook_assisted_image_preparation_failure_isolation(
    tmp_path: Path,
    failure_destination: PublishingDestination,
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
        name="WordPress Account",
        destination=PublishingDestination.WORDPRESS,
    )

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    preparation_error = RuntimeError(
        "Image preparation failed."
    )

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)
    wordpress_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    instagram_publisher.publish.return_value = None
    wordpress_publisher.publish.return_value = None

    regular_instagram_factory = Mock()

    context_factory = Mock(
        return_value=instagram_publisher,
    )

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

    prepared_by_destination = {}

    def prepare_images(
        *,
        attachments,
        destination,
        output_directory,
    ):
        assert attachments == (attachment,)
        assert output_directory == tmp_path / str(destination)

        if destination is failure_destination:
            raise preparation_error

        prepared = (
            PreparedImage(
                source=attachment,
                destination=destination,
                path=output_directory / "prepared.jpg",
            ),
        )

        prepared_by_destination[destination] = prepared

        return prepared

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

    request = PublishRequest(
        post=Post(
            text="Image preparation failure isolation",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, wordpress, facebook),
    )

    progress = Mock()

    results = service.execute(
        request,
        on_progress=progress,
    )

    assert len(results) == 3

    instagram_result, wordpress_result, facebook_result = results

    assert instagram_result.account is instagram
    assert wordpress_result.account is wordpress
    assert facebook_result.account is facebook

    assert instagram_result.succeeded is False
    assert wordpress_result.succeeded is True
    assert wordpress_result.error is None

    if failure_destination is PublishingDestination.FACEBOOK:
        assert facebook_result.succeeded is False
        assert facebook_result.error is preparation_error

        assert isinstance(instagram_result.error, ValueError)

        assert (
            "The required Facebook photo was not published."
            in str(instagram_result.error)
        )

        facebook_publisher.publish.assert_not_called()

        expected_preparation_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.WORDPRESS,
        ]

        expected_cleanup_order = [
            PublishingDestination.WORDPRESS,
        ]

    else:
        assert facebook_result.succeeded is True
        assert facebook_result.error is None

        assert instagram_result.error is preparation_error

        facebook_publisher.publish.assert_called_once()

        expected_preparation_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.INSTAGRAM,
            PublishingDestination.WORDPRESS,
        ]

        expected_cleanup_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.WORDPRESS,
        ]

    instagram_publisher.publish.assert_not_called()
    wordpress_publisher.publish.assert_called_once()

    regular_instagram_factory.assert_not_called()
    context_factory.assert_not_called()

    assert [
        entry.kwargs["destination"]
        for entry in image_preparation.prepare_all.call_args_list
    ] == expected_preparation_order

    assert [
        entry.args[0]
        for entry in image_preparation.cleanup.call_args_list
    ] == [
        prepared_by_destination[destination]
        for destination in expected_cleanup_order
    ]

    assert all(
        result.cleanup_error is None
        for result in results
    )

    assert progress.call_count == 3

    assert [
        entry.args[0].account
        for entry in progress.call_args_list
    ] == [
        facebook,
        instagram,
        wordpress,
    ]


@pytest.mark.parametrize(
    "failure_message",
    [
        "Facebook image URL retrieval failed.",
        "Facebook did not return a trusted image URL.",
        "Facebook Page access token is missing.",
    ],
)
def test_facebook_hosted_url_failure_preserves_facebook_publication(
    tmp_path: Path,
    failure_message: str,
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
        name="WordPress Account",
        destination=PublishingDestination.WORDPRESS,
    )

    source_path = tmp_path / "source.jpg"
    source_path.write_bytes(b"source-image")

    attachment = ImageAttachment(path=source_path)

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    retrieval_error = ValueError(failure_message)

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)
    wordpress_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    wordpress_publisher.publish.return_value = None

    image_url_provider = Mock(
        spec=FacebookBackedInstagramImageUrlProvider,
    )

    image_url_provider.get_public_url.side_effect = retrieval_error

    instagram_api_publish = Mock()

    def publish_instagram(prepared_post):
        image_url = image_url_provider.get_public_url(
            prepared_post.images[0].path,
        )

        instagram_api_publish(image_url)

    instagram_publisher.publish.side_effect = publish_instagram

    regular_instagram_factory = Mock()

    context_factory = Mock(
        return_value=instagram_publisher,
    )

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

    publication_repository = Mock(spec=PublicationRepository)
    clock = Mock(spec=Clock)

    service = PublishPost(
        publisher_router=router,
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        publication_repository=publication_repository,
        clock=clock,
        facebook_assisted_instagram=True,
    )

    request = PublishRequest(
        post=Post(
            text="Facebook-hosted URL failure regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, wordpress, facebook),
    )

    results = service.execute(request)

    assert len(results) == 3

    instagram_result, wordpress_result, facebook_result = results

    assert instagram_result.account is instagram
    assert wordpress_result.account is wordpress
    assert facebook_result.account is facebook

    assert instagram_result.succeeded is False
    assert instagram_result.error is retrieval_error

    assert facebook_result.succeeded is True
    assert facebook_result.error is None

    assert wordpress_result.succeeded is True
    assert wordpress_result.error is None

    facebook_publisher.publish.assert_called_once()
    instagram_publisher.publish.assert_called_once()
    wordpress_publisher.publish.assert_called_once()

    regular_instagram_factory.assert_not_called()
    context_factory.assert_called_once()

    context_account, context = context_factory.call_args.args

    assert context_account is instagram
    assert context.facebook_account is facebook
    assert context.receipt is receipt

    image_url_provider.get_public_url.assert_called_once_with(
        context.image_path,
    )

    instagram_api_publish.assert_not_called()

    assert publication_repository.add.call_count == 2

    assert [
        entry.args[0].account
        for entry in publication_repository.add.call_args_list
    ] == [
        facebook,
        wordpress,
    ]

    assert image_preparation.prepare_all.call_count == 3
    assert image_preparation.cleanup.call_count == 3

    assert all(
        result.cleanup_error is None
        for result in results
    )

    assert all(
        result.persistence_error is None
        for result in results
    )


@pytest.mark.parametrize(
    "uncertain_destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
        PublishingDestination.WORDPRESS,
    ],
)
@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_uncertain_publication_preserves_independent_results(
    tmp_path: Path,
    uncertain_destination: PublishingDestination,
    cleanup_fails: bool,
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
    wordpress_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    instagram_publisher.publish.return_value = None
    wordpress_publisher.publish.return_value = None

    publishers = {
        PublishingDestination.FACEBOOK: facebook_publisher,
        PublishingDestination.INSTAGRAM: instagram_publisher,
        PublishingDestination.WORDPRESS: wordpress_publisher,
    }

    publication_error = PublicationOutcomeUnknownError(
        "Remote publication could not be confirmed."
    )

    publishers[
        uncertain_destination
    ].publish.side_effect = publication_error

    regular_instagram_factory = Mock()

    context_factory = Mock(
        return_value=instagram_publisher,
    )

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

    prepared_by_destination: dict[
        PublishingDestination,
        tuple[PreparedImage, ...],
    ] = {}

    def prepare_images(
        *,
        attachments: tuple[ImageAttachment, ...],
        destination: PublishingDestination,
        output_directory: Path,
    ) -> tuple[PreparedImage, ...]:
        assert attachments == (attachment,)
        assert output_directory == tmp_path / str(destination)

        prepared = (
            PreparedImage(
                source=attachment,
                destination=destination,
                path=output_directory / "prepared.jpg",
            ),
        )

        prepared_by_destination[destination] = prepared

        return prepared

    image_preparation.prepare_all.side_effect = prepare_images

    cleanup_error = RuntimeError(
        "Prepared image cleanup failed."
    )

    def cleanup_images(
            images: tuple[PreparedImage, ...],
    ) -> None:
        if (
                cleanup_fails
                and images == prepared_by_destination.get(
                uncertain_destination
            )
        ):
            raise cleanup_error

    image_preparation.cleanup.side_effect = cleanup_images

    publication_repository = Mock(spec=PublicationRepository)

    service = PublishPost(
        publisher_router=router,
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
            text="Publication uncertainty regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, wordpress, facebook),
    )

    progress = Mock()

    results = service.execute(
        request,
        on_progress=progress,
    )

    assert len(results) == 3

    assert tuple(
        result.account for result in results
    ) == request.accounts

    instagram_result, wordpress_result, facebook_result = results

    results_by_destination = {
        result.account.destination: result
        for result in results
    }

    uncertain_result = results_by_destination[
        uncertain_destination
    ]

    assert uncertain_result.succeeded is False
    assert uncertain_result.error is publication_error
    assert uncertain_result.outcome_unknown is True
    assert uncertain_result.retry_eligible is False
    assert uncertain_result.persistence_error is None

    assert uncertain_result.cleanup_error is (
        cleanup_error if cleanup_fails else None
    )

    facebook_publisher.publish.assert_called_once()
    wordpress_publisher.publish.assert_called_once()
    regular_instagram_factory.assert_not_called()

    if uncertain_destination is PublishingDestination.FACEBOOK:
        assert instagram_result.succeeded is False
        assert isinstance(instagram_result.error, ValueError)
        assert instagram_result.outcome_unknown is False

        assert wordpress_result.succeeded is True

        instagram_publisher.publish.assert_not_called()
        context_factory.assert_not_called()

        expected_history = [wordpress]

        expected_preparation_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.WORDPRESS,
        ]

    elif uncertain_destination is PublishingDestination.INSTAGRAM:
        assert facebook_result.succeeded is True
        assert wordpress_result.succeeded is True

        instagram_publisher.publish.assert_called_once()
        context_factory.assert_called_once()

        expected_history = [facebook, wordpress]

        expected_preparation_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.INSTAGRAM,
            PublishingDestination.WORDPRESS,
        ]

    else:
        assert facebook_result.succeeded is True
        assert instagram_result.succeeded is True

        instagram_publisher.publish.assert_called_once()
        context_factory.assert_called_once()

        expected_history = [facebook, instagram]

        expected_preparation_order = [
            PublishingDestination.FACEBOOK,
            PublishingDestination.INSTAGRAM,
            PublishingDestination.WORDPRESS,
        ]

    assert [
        entry.args[0].account
        for entry in publication_repository.add.call_args_list
    ] == expected_history

    assert [
        entry.kwargs["destination"]
        for entry in image_preparation.prepare_all.call_args_list
    ] == expected_preparation_order

    assert [
        entry.args[0]
        for entry in image_preparation.cleanup.call_args_list
    ] == [
        prepared_by_destination[destination]
        for destination in expected_preparation_order
    ]

    for result in results:
        assert result.persistence_error is None

        if result is not uncertain_result:
            assert result.cleanup_error is None

        if result.succeeded:
            assert result.error is None
            assert result.outcome_unknown is False
            assert result.retry_eligible is False

    assert [
        entry.args[0]
        for entry in progress.call_args_list
    ] == [
        facebook_result,
        instagram_result,
        wordpress_result,
    ]

    retry_request = BuildRetryRequest.execute(
        original_request=request,
        results=results,
        facebook_assisted_instagram=True,
    )

    assert retry_request is None
