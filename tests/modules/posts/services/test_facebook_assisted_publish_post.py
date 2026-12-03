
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
from socialflow.modules.posts.services.publication_operation_snapshot import (
    PublicationOperationSnapshot,
)
from socialflow.modules.posts.services.facebook_assisted_publication_context import (
    FacebookAssistedPublicationContext,
)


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
