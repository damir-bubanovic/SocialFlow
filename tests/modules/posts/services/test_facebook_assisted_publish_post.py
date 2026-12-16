"""Facebook-assisted publication orchestration tests."""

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


@pytest.mark.parametrize("use_operation_router", [False, True])
@pytest.mark.parametrize("instagram_first", [False, True])
@pytest.mark.parametrize("persistence_fails", [False, True])
@pytest.mark.parametrize(
    "cleanup_failure_destination",
    [
        None,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_facebook_assisted_publishing_executes_facebook_first(
    tmp_path: Path,
    instagram_first: bool,
    persistence_fails: bool,
    cleanup_failure_destination: PublishingDestination | None,
    use_operation_router: bool,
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

    facebook_image = PreparedImage(
        source=attachment,
        destination=PublishingDestination.FACEBOOK,
        path=tmp_path / "facebook.jpg",
    )

    instagram_image = PreparedImage(
        source=attachment,
        destination=PublishingDestination.INSTAGRAM,
        path=tmp_path / "instagram.jpg",
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook.id,
        page_id="123456789",
        photo_id="987654321",
    )

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    instagram_publisher.publish.return_value = None

    regular_instagram_factory = Mock()

    context_factory = Mock(
        return_value=instagram_publisher,
    )

    execution = Mock()

    execution.attach_mock(
        facebook_publisher.publish,
        "publish_facebook",
    )

    execution.attach_mock(
        context_factory,
        "resolve_instagram",
    )

    execution.attach_mock(
        instagram_publisher.publish,
        "publish_instagram",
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

        if destination is PublishingDestination.FACEBOOK:
            return (facebook_image,)

        return (instagram_image,)


    image_preparation.prepare_all.side_effect = prepare_images

    cleanup_error = RuntimeError(
        "Prepared image cleanup failed."
    )

    if cleanup_failure_destination is PublishingDestination.FACEBOOK:
        image_preparation.cleanup.side_effect = [
            cleanup_error,
            None,
        ]

    elif cleanup_failure_destination is PublishingDestination.INSTAGRAM:
        image_preparation.cleanup.side_effect = [
            None,
            cleanup_error,
        ]

    publication_repository = Mock(spec=PublicationRepository)

    clock = Mock(spec=Clock)

    persistence_error = RuntimeError(
        "Facebook publication history persistence failed."
    )

    if persistence_fails:
        publication_repository.add.side_effect = [
            persistence_error,
            None,
        ]

    configuration_provider = Mock(return_value=True)

    original_router = Mock(spec=PublisherRouter)

    operation_router_factory = Mock(
        return_value=router.snapshot(),
    )

    service = PublishPost(
        publisher_router=(
            original_router
            if use_operation_router
            else router
        ),
        operation_router_factory=(
            operation_router_factory
            if use_operation_router
            else None
        ),
        publication_id_generator=Mock(
            spec=PublicationIdGenerator,
        ),
        image_preparation_service=image_preparation,
        image_output_directory=tmp_path,
        publication_repository=publication_repository,
        clock=clock,
        facebook_assisted_instagram=configuration_provider,
    )

    accounts = (
        (instagram, facebook)
        if instagram_first
        else (facebook, instagram)
    )

    request = PublishRequest(
        post=Post(
            text="Facebook-assisted Instagram publication",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=accounts,
    )

    results = service.execute(request)

    if use_operation_router:
        operation_router_factory.assert_called_once_with()
    else:
        operation_router_factory.assert_not_called()

    original_router.publisher_for_account.assert_not_called()

    original_router.publisher_for_account_with_context.assert_not_called()

    assert len(results) == 2
    assert all(result.succeeded for result in results)

    assert tuple(
        result.account for result in results
    ) == accounts

    facebook_publisher.publish.assert_called_once()
    instagram_publisher.publish.assert_called_once()
    context_factory.assert_called_once()
    regular_instagram_factory.assert_not_called()

    assert [
        entry[0] for entry in execution.mock_calls
    ] == [
        "publish_facebook",
        "resolve_instagram",
        "publish_instagram",
    ]

    context_account, context = context_factory.call_args.args

    assert context_account is instagram
    assert context.facebook_account is facebook
    assert context.receipt is receipt
    assert context.image_path == instagram_image.path

    assert image_preparation.cleanup.call_count == 2


    assert publication_repository.add.call_count == 2

    publications = [
        entry.args[0]
        for entry in publication_repository.add.call_args_list
    ]

    assert publications[0].account is facebook
    assert publications[1].account is instagram

    assert all(
        publication.post is request.post
        for publication in publications
    )

    results_by_account = {
        result.account.id: result
        for result in results
    }

    facebook_result = results_by_account[facebook.id]
    instagram_result = results_by_account[instagram.id]

    assert facebook_result.succeeded is True
    assert instagram_result.succeeded is True

    if persistence_fails:
        assert facebook_result.persistence_error is persistence_error
    else:
        assert facebook_result.persistence_error is None

    assert instagram_result.persistence_error is None


    if cleanup_failure_destination is PublishingDestination.FACEBOOK:
        assert facebook_result.cleanup_error is cleanup_error
    else:
        assert facebook_result.cleanup_error is None

    if cleanup_failure_destination is PublishingDestination.INSTAGRAM:
        assert instagram_result.cleanup_error is cleanup_error
    else:
        assert instagram_result.cleanup_error is None

    assert facebook_result.error is None
    assert instagram_result.error is None

    assert image_preparation.cleanup.call_args_list[0].args == (
        (facebook_image,),
    )

    assert image_preparation.cleanup.call_args_list[1].args == (
        (instagram_image,),
    )


@pytest.mark.parametrize("first_instagram_fails", [False, True])
def test_facebook_assisted_publishing_reuses_single_facebook_receipt(
    tmp_path: Path,
    first_instagram_fails: bool,
) -> None:
    facebook = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    first_instagram = Account(
        name="First Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    second_instagram = Account(
        name="Second Instagram Account",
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
    first_instagram_publisher = Mock(spec=Publisher)
    second_instagram_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.return_value = receipt
    first_instagram_publisher.publish.return_value = None
    second_instagram_publisher.publish.return_value = None

    instagram_error = RuntimeError(
        "First Instagram publication failed."
    )

    if first_instagram_fails:
        first_instagram_publisher.publish.side_effect = (
            instagram_error
        )

    context_factory = Mock(
        side_effect=[
            first_instagram_publisher,
            second_instagram_publisher,
        ],
    )

    regular_instagram_factory = Mock()

    execution = Mock()

    execution.attach_mock(
        facebook_publisher.publish,
        "publish_facebook",
    )

    execution.attach_mock(
        first_instagram_publisher.publish,
        "publish_first_instagram",
    )

    execution.attach_mock(
        second_instagram_publisher.publish,
        "publish_second_instagram",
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
        first_instagram,
        facebook,
        second_instagram,
    )

    request = PublishRequest(
        post=Post(
            text="Shared Facebook receipt regression",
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

    first_result, facebook_result, second_result = results

    assert facebook_result.succeeded is True
    assert facebook_result.error is None

    assert second_result.succeeded is True
    assert second_result.error is None

    if first_instagram_fails:
        assert first_result.succeeded is False
        assert first_result.error is instagram_error
    else:
        assert first_result.succeeded is True
        assert first_result.error is None

    facebook_publisher.publish.assert_called_once()
    first_instagram_publisher.publish.assert_called_once()
    second_instagram_publisher.publish.assert_called_once()

    regular_instagram_factory.assert_not_called()

    assert context_factory.call_count == 2

    first_account, first_context = (
        context_factory.call_args_list[0].args
    )

    second_account, second_context = (
        context_factory.call_args_list[1].args
    )

    assert first_account is first_instagram
    assert second_account is second_instagram

    assert first_context is not second_context

    for context in (first_context, second_context):
        assert context.facebook_account is facebook
        assert context.receipt is receipt

        assert context.image_path == (
            tmp_path
            / str(PublishingDestination.INSTAGRAM)
            / "prepared.jpg"
        )

    assert [
        entry[0]
        for entry in execution.mock_calls
    ] == [
        "publish_facebook",
        "publish_first_instagram",
        "publish_second_instagram",
    ]

    assert image_preparation.prepare_all.call_count == 3
    assert image_preparation.cleanup.call_count == 3

    assert progress.call_count == 3

    assert [
        entry.args[0].account
        for entry in progress.call_args_list
    ] == [
        facebook,
        first_instagram,
        second_instagram,
    ]


def test_facebook_receipt_does_not_survive_between_operations(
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

    facebook_error = RuntimeError(
        "Second Facebook publication failed."
    )

    facebook_publisher = Mock(spec=Publisher)
    instagram_publisher = Mock(spec=Publisher)

    facebook_publisher.publish.side_effect = [
        receipt,
        facebook_error,
    ]

    instagram_publisher.publish.return_value = None

    context_factory = Mock(
        return_value=instagram_publisher,
    )

    regular_instagram_factory = Mock()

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
            text="Publication lifecycle regression",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        accounts=(instagram, facebook),
    )

    first_results = service.execute(request)

    assert len(first_results) == 2

    assert all(
        result.succeeded
        for result in first_results
    )

    context_factory.assert_called_once()
    instagram_publisher.publish.assert_called_once()

    _, first_context = context_factory.call_args.args

    assert first_context.receipt is receipt

    second_results = service.execute(request)

    assert len(second_results) == 2

    instagram_result, facebook_result = second_results

    assert instagram_result.account is instagram
    assert facebook_result.account is facebook

    assert facebook_result.succeeded is False
    assert facebook_result.error is facebook_error

    assert instagram_result.succeeded is False
    assert isinstance(instagram_result.error, ValueError)

    assert (
        "The required Facebook photo was not published."
        in str(instagram_result.error)
    )

    assert facebook_publisher.publish.call_count == 2

    context_factory.assert_called_once()
    instagram_publisher.publish.assert_called_once()
    regular_instagram_factory.assert_not_called()

    assert image_preparation.prepare_all.call_count == 3
    assert image_preparation.cleanup.call_count == 3
