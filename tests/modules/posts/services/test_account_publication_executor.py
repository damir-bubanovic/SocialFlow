"""Independent tests for the account publication lifecycle."""

import logging
from dataclasses import replace
from datetime import datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.services.account_publication_executor import (
    AccountPublicationExecutor,
)
from socialflow.modules.posts.services.prepared_image import PreparedImage
from socialflow.modules.posts.services.publication_receipt_tracker import (
    PublicationReceiptTracker,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)


@pytest.fixture
def execution(tmp_path):
    account = Account(
        name="Test account",
        destination=PublishingDestination.FACEBOOK,
    )
    publisher = Mock()
    publisher.publish.return_value = None

    router = Mock()
    router.publisher_for_account.return_value = publisher

    preparation = Mock()
    repository = Mock()

    publication_id = PublicationId(
        UUID("12345678-1234-5678-1234-567812345678")
    )
    generator = Mock()
    generator.generate.return_value = publication_id

    clock = Mock()
    clock.now.return_value = datetime(
        2026, 12, 16, tzinfo=timezone.utc
    )

    output_directory = tmp_path / "prepared"

    executor = AccountPublicationExecutor(
        image_preparation_service=preparation,
        image_output_directory=output_directory,
        publication_repository=repository,
        publication_id_generator=generator,
        clock=clock,
    )

    post = Post(
        text="Test publication",
        language=Language.ENGLISH,
    )

    request = PublishRequest(
        post=post,
        accounts=(account,),
    )

    arguments = {
        "account": account,
        "request": request,
        "operation_router": router,
        "assisted_publishing": False,
        "facebook_account": None,
        "dependency_error": None,
        "receipt_tracker": PublicationReceiptTracker(),
        "logger": logging.getLogger(__name__),
    }

    return Mock(
        executor=executor,
        arguments=arguments,
        account=account,
        publisher=publisher,
        router=router,
        preparation=preparation,
        repository=repository,
        generator=generator,
        clock=clock,
        publication_id=publication_id,
        output_directory=output_directory,
    )


@pytest.fixture
def image_execution(execution, tmp_path):
    source_path = tmp_path / "source.png"
    source_path.touch()

    attachment = ImageAttachment(path=source_path)

    prepared = PreparedImage(
        source=attachment,
        destination=execution.account.destination,
        path=tmp_path / "prepared.png",
    )

    post = Post(
        text="Image publication",
        language=Language.ENGLISH,
        images=(attachment,),
    )

    execution.arguments["request"] = PublishRequest(
        post=post,
        accounts=(execution.account,),
    )

    execution.preparation.prepare_all.return_value = (prepared,)
    execution.prepared = prepared

    return execution


def test_execute_publishes_and_records_history(execution):
    result = execution.executor.execute(**execution.arguments)

    assert result.account is execution.account
    assert result.succeeded is True
    assert result.error is None
    assert result.cleanup_error is None
    assert result.persistence_error is None

    execution.router.publisher_for_account.assert_called_once_with(
        execution.account
    )
    execution.router.publisher_for_account_with_context.assert_not_called()
    execution.publisher.publish.assert_called_once()

    prepared_post = execution.publisher.publish.call_args.args[0]
    assert prepared_post.source is execution.arguments["request"].post
    assert prepared_post.images == ()

    execution.repository.add.assert_called_once()
    publication = execution.repository.add.call_args.args[0]

    assert publication.account is execution.account
    assert publication.post is prepared_post.source
    assert publication.id == execution.publication_id
    assert publication.published_at == execution.clock.now.return_value

    execution.generator.generate.assert_called_once_with()
    execution.clock.now.assert_called_once_with()
    execution.preparation.prepare_all.assert_not_called()
    execution.preparation.cleanup.assert_not_called()


def test_execute_preserves_publisher_failure(execution):
    error = RuntimeError("Publication failed")
    execution.publisher.publish.side_effect = error

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is False
    assert result.error is error
    assert result.persistence_error is None
    assert result.cleanup_error is None

    execution.repository.add.assert_not_called()
    execution.generator.generate.assert_not_called()
    execution.preparation.cleanup.assert_not_called()


def test_execute_isolates_history_persistence_failure(execution):
    error = OSError("History unavailable")
    execution.repository.add.side_effect = error

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is True
    assert result.error is None
    assert result.persistence_error is error

    execution.publisher.publish.assert_called_once()
    execution.repository.add.assert_called_once()


def test_execute_prepares_images_for_destination(image_execution):
    execution = image_execution

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is True

    execution.preparation.prepare_all.assert_called_once_with(
        attachments=execution.arguments["request"].post.images,
        destination=execution.account.destination,
        output_directory=(
            execution.output_directory
            / str(execution.account.destination)
        ),
    )

    prepared_post = execution.publisher.publish.call_args.args[0]
    assert prepared_post.images == (execution.prepared,)

    execution.preparation.cleanup.assert_called_once_with(
        (execution.prepared,)
    )


def test_execute_stops_after_image_preparation_failure(image_execution):
    execution = image_execution
    error = OSError("Preparation failed")
    execution.preparation.prepare_all.side_effect = error

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is False
    assert result.error is error

    execution.router.publisher_for_account.assert_not_called()
    execution.publisher.publish.assert_not_called()
    execution.repository.add.assert_not_called()
    execution.preparation.cleanup.assert_not_called()


@pytest.mark.parametrize("publication_fails", [False, True])
def test_execute_cleans_images_after_publication(
    image_execution,
    publication_fails,
):
    execution = image_execution
    error = RuntimeError("Publication failed")

    if publication_fails:
        execution.publisher.publish.side_effect = error

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is not publication_fails
    assert result.error is (error if publication_fails else None)

    execution.preparation.cleanup.assert_called_once_with(
        (execution.prepared,)
    )


@pytest.mark.parametrize("publication_fails", [False, True])
def test_execute_preserves_outcome_when_cleanup_fails(
    image_execution,
    publication_fails,
):
    execution = image_execution

    publication_error = RuntimeError("Publication failed")
    cleanup_error = OSError("Cleanup failed")

    if publication_fails:
        execution.publisher.publish.side_effect = publication_error

    execution.preparation.cleanup.side_effect = cleanup_error

    result = execution.executor.execute(**execution.arguments)

    assert result.account is execution.account
    assert result.succeeded is not publication_fails
    assert result.error is (
        publication_error if publication_fails else None
    )
    assert result.cleanup_error is cleanup_error
    assert result.persistence_error is None

    execution.preparation.cleanup.assert_called_once_with(
        (execution.prepared,)
    )

    if publication_fails:
        execution.repository.add.assert_not_called()
    else:
        execution.repository.add.assert_called_once()


def test_execute_preserves_persistence_and_cleanup_errors(image_execution):
    execution = image_execution

    persistence_error = OSError("History unavailable")
    cleanup_error = OSError("Cleanup failed")

    execution.repository.add.side_effect = persistence_error
    execution.preparation.cleanup.side_effect = cleanup_error

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is True
    assert result.error is None
    assert result.persistence_error is persistence_error
    assert result.cleanup_error is cleanup_error


@pytest.fixture
def assisted_execution(image_execution):
    execution = image_execution
    facebook_account = execution.account

    instagram_account = Account(
        name="Instagram account",
        destination=PublishingDestination.INSTAGRAM,
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=facebook_account.id,
        page_id="facebook-page",
        photo_id="facebook-photo",
    )

    original_request = execution.arguments["request"]

    execution.arguments.update(
        {
            "account": instagram_account,
            "request": PublishRequest(
                post=original_request.post,
                accounts=(facebook_account, instagram_account),
            ),
            "assisted_publishing": True,
            "facebook_account": facebook_account,
        }
    )

    execution.account = instagram_account
    execution.facebook_account = facebook_account
    execution.receipt = receipt

    execution.arguments[
        "receipt_tracker"
    ].record_facebook_receipt(receipt)

    execution.prepared = replace(
        execution.prepared,
        destination=PublishingDestination.INSTAGRAM,
    )

    execution.preparation.prepare_all.return_value = (
        execution.prepared,
    )

    execution.router.publisher_for_account_with_context.return_value = (
        execution.publisher
    )

    return execution


@pytest.mark.parametrize(
    ("dependency_case", "expected_message"),
    [
        ("error", "Dependency unavailable"),
        ("account", "A Facebook publishing dependency is required."),
        ("receipt", "The required Facebook photo was not published."),
    ],
)
def test_execute_rejects_missing_assisted_dependencies(
    assisted_execution,
    dependency_case,
    expected_message,
):
    execution = assisted_execution
    dependency_error = ValueError(expected_message)

    if dependency_case == "error":
        execution.arguments["dependency_error"] = dependency_error
    elif dependency_case == "account":
        execution.arguments["facebook_account"] = None
    else:
        execution.arguments["receipt_tracker"] = (
            PublicationReceiptTracker()
        )

    result = execution.executor.execute(**execution.arguments)

    assert result.account is execution.account
    assert result.succeeded is False
    assert isinstance(result.error, ValueError)
    assert str(result.error) == expected_message

    if dependency_case == "error":
        assert result.error is dependency_error

    assert result.cleanup_error is None
    assert result.persistence_error is None

    execution.preparation.prepare_all.assert_not_called()
    execution.router.publisher_for_account.assert_not_called()
    execution.router.publisher_for_account_with_context.assert_not_called()
    execution.publisher.publish.assert_not_called()
    execution.repository.add.assert_not_called()
    execution.preparation.cleanup.assert_not_called()


@pytest.mark.parametrize("image_count", [0, 2])
def test_execute_rejects_invalid_assisted_image_count(
    assisted_execution,
    image_count,
):
    execution = assisted_execution

    prepared_images = tuple(
        replace(
            execution.prepared,
            path=execution.prepared.path.with_name(
                f"prepared-{index}.png"
            ),
        )
        for index in range(image_count)
    )

    execution.preparation.prepare_all.return_value = prepared_images

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is False
    assert isinstance(result.error, ValueError)
    assert str(result.error) == (
        "Facebook-assisted publication context is incomplete."
    )

    execution.preparation.prepare_all.assert_called_once()
    execution.router.publisher_for_account.assert_not_called()
    execution.router.publisher_for_account_with_context.assert_not_called()
    execution.publisher.publish.assert_not_called()
    execution.repository.add.assert_not_called()

    if prepared_images:
        execution.preparation.cleanup.assert_called_once_with(
            prepared_images
        )
    else:
        execution.preparation.cleanup.assert_not_called()


def test_execute_routes_assisted_instagram_with_context(
    assisted_execution,
):
    execution = assisted_execution

    result = execution.executor.execute(**execution.arguments)

    assert result.account is execution.account
    assert result.succeeded is True
    assert result.error is None
    assert result.cleanup_error is None
    assert result.persistence_error is None

    execution.router.publisher_for_account.assert_not_called()

    context_route = execution.router.publisher_for_account_with_context
    context_route.assert_called_once()

    arguments = context_route.call_args.kwargs
    context = arguments["context"]

    assert arguments["account"] is execution.account
    assert context.facebook_account is execution.facebook_account
    assert context.receipt is execution.receipt
    assert context.image_path == execution.prepared.path

    execution.preparation.prepare_all.assert_called_once_with(
        attachments=execution.arguments["request"].post.images,
        destination=PublishingDestination.INSTAGRAM,
        output_directory=(
            execution.output_directory
            / str(PublishingDestination.INSTAGRAM)
        ),
    )

    execution.publisher.publish.assert_called_once()
    prepared_post = execution.publisher.publish.call_args.args[0]

    assert prepared_post.source is execution.arguments["request"].post
    assert prepared_post.images == (execution.prepared,)

    execution.repository.add.assert_called_once()
    execution.preparation.cleanup.assert_called_once_with(
        (execution.prepared,)
    )


@pytest.mark.parametrize(
    "receipt_case",
    [
        "matching",
        "assistance_disabled",
        "different_account",
        "wrong_account_id",
        "missing_receipt",
    ],
)
def test_execute_records_only_qualifying_facebook_receipts(
    execution,
    receipt_case,
):
    account = execution.account

    execution.arguments.update(
        assisted_publishing=True,
        facebook_account=account,
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=account.id,
        page_id="facebook-page",
        photo_id="facebook-photo",
    )

    if receipt_case == "assistance_disabled":
        execution.arguments["assisted_publishing"] = False

    elif receipt_case == "different_account":
        execution.arguments["facebook_account"] = replace(account)

    elif receipt_case == "wrong_account_id":
        other_account = Account(
            name="Other Facebook account",
            destination=PublishingDestination.FACEBOOK,
        )
        receipt = replace(
            receipt,
            account_id=other_account.id,
        )

    execution.publisher.publish.return_value = (
        None if receipt_case == "missing_receipt" else receipt
    )

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is True
    assert result.error is None
    assert result.persistence_error is None

    tracker = execution.arguments["receipt_tracker"]

    if receipt_case == "matching":
        assert tracker.get_facebook_receipt(account.id) is receipt
    else:
        assert tracker.get_facebook_receipt(account.id) is None
        assert tracker.get_facebook_receipt(receipt.account_id) is None

    execution.router.publisher_for_account.assert_called_once_with(
        account
    )
    execution.router.publisher_for_account_with_context.assert_not_called()
    execution.publisher.publish.assert_called_once()
    execution.repository.add.assert_called_once()


def test_execute_records_receipt_before_history_and_cleanup(
    image_execution,
):
    execution = image_execution
    account = execution.account

    execution.arguments.update(
        assisted_publishing=True,
        facebook_account=account,
    )

    tracker = execution.arguments["receipt_tracker"]

    receipt = FacebookPhotoPublicationReceipt(
        account_id=account.id,
        page_id="facebook-page",
        photo_id="facebook-photo",
    )

    events = []
    persistence_error = OSError("History unavailable")

    def publish(post):
        assert post.images == (execution.prepared,)
        assert tracker.get_facebook_receipt(account.id) is None
        events.append("publish")
        return receipt

    def persist(publication):
        assert publication.account is account
        assert tracker.get_facebook_receipt(account.id) is receipt
        events.append("history")
        raise persistence_error

    def cleanup(images):
        assert tracker.get_facebook_receipt(account.id) is receipt
        assert images == (execution.prepared,)
        events.append("cleanup")

    execution.publisher.publish.side_effect = publish
    execution.repository.add.side_effect = persist
    execution.preparation.cleanup.side_effect = cleanup

    result = execution.executor.execute(**execution.arguments)

    assert result.succeeded is True
    assert result.error is None
    assert result.persistence_error is persistence_error
    assert result.cleanup_error is None

    assert events == ["publish", "history", "cleanup"]
    assert tracker.get_facebook_receipt(account.id) is receipt


def test_execute_cleans_images_after_context_routing_failure(
    assisted_execution,
):
    execution = assisted_execution
    error = RuntimeError("Context routing failed")

    execution.router.publisher_for_account_with_context.side_effect = (
        error
    )

    result = execution.executor.execute(**execution.arguments)

    assert result.account is execution.account
    assert result.succeeded is False
    assert result.error is error
    assert result.persistence_error is None
    assert result.cleanup_error is None

    execution.router.publisher_for_account.assert_not_called()
    execution.router.publisher_for_account_with_context.assert_called_once()
    execution.publisher.publish.assert_not_called()
    execution.repository.add.assert_not_called()

    execution.preparation.cleanup.assert_called_once_with(
        (execution.prepared,)
    )

    tracker = execution.arguments["receipt_tracker"]

    assert tracker.get_facebook_receipt(
        execution.facebook_account.id
    ) is execution.receipt


def test_execute_logs_structured_publishing_failure(
    execution,
    caplog,
):
    error = ConnectionError("Confidential connection details")
    execution.publisher.publish.side_effect = error

    with caplog.at_level(logging.ERROR):
        result = execution.executor.execute(
            **execution.arguments
        )

    assert result.succeeded is False
    assert result.error is error

    assert "Publishing failed for destination" in caplog.text
    assert "exception=ConnectionError" in caplog.text
    assert "category=transient" in caplog.text
    assert "reason=A publishing connection failed." in caplog.text

    assert "Confidential connection details" not in caplog.text
    assert execution.account.name not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )


def test_execute_logs_structured_api_failure(
    execution,
    caplog,
):
    error = FacebookApiError(
        message="Confidential API response",
        status_code=403,
        code=200,
        subcode=123,
        is_transient=False,
    )

    execution.publisher.publish.side_effect = error

    with caplog.at_level(logging.ERROR):
        result = execution.executor.execute(
            **execution.arguments
        )

    assert result.succeeded is False
    assert result.error is error

    assert "exception=FacebookApiError" in caplog.text
    assert "http_status=403" in caplog.text
    assert "api_code=200" in caplog.text
    assert "api_subcode=123" in caplog.text
    assert "transient=false" in caplog.text
    assert "category=permanent" in caplog.text
    assert "reason=Insufficient platform permissions." in caplog.text

    assert "Confidential API response" not in caplog.text


def test_execute_diagnostic_logs_do_not_expose_secrets(
    execution,
    caplog,
):
    error = FacebookApiError(
        message=(
            "access_token=secret-token "
            "password=secret-password "
            "https://private.example.com"
        ),
        code=190,
        error_type="Confidential API error type",
    )

    execution.publisher.publish.side_effect = error

    with caplog.at_level(logging.ERROR):
        result = execution.executor.execute(
            **execution.arguments
        )

    assert result.succeeded is False
    assert result.error is error

    assert "api_code=190" in caplog.text
    assert "reason=Access token expired or invalid." in caplog.text

    assert "secret-token" not in caplog.text
    assert "secret-password" not in caplog.text
    assert "private.example.com" not in caplog.text
    assert "Confidential API error type" not in caplog.text
    assert execution.account.name not in caplog.text
    assert str(execution.account.id) not in caplog.text


def test_execute_logs_unknown_error_safely(
    execution,
    caplog,
):
    error = ValueError("Confidential validation details")
    execution.publisher.publish.side_effect = error

    with caplog.at_level(logging.ERROR):
        result = execution.executor.execute(
            **execution.arguments
        )

    assert result.succeeded is False
    assert result.error is error

    assert "exception=ValueError" in caplog.text
    assert "category=unknown" in caplog.text
    assert "reason=Publishing encountered an invalid value." in caplog.text

    assert "Confidential validation details" not in caplog.text