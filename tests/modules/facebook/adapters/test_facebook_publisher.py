from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest.mock import Mock, call
from uuid import UUID
import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.facebook.adapters.facebook_publisher import (
    FacebookPublisher,
)
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from pathlib import Path

from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.posts.services.prepared_image import (
    PreparedImage,
)
from socialflow.modules.facebook.api.facebook_api_error import (
    FacebookApiError,
)
from socialflow.modules.facebook.auth.facebook_page_access import (
    FacebookPageAccessError,
)
from socialflow.modules.posts.models.tag import Tag


TEST_ACCOUNT_ID = AccountId(
    UUID("12345678-1234-5678-1234-567812345678")
)

def make_account():
    config = Mock()
    config.is_complete.return_value = True
    config.normalized.return_value = SimpleNamespace(
        page_id="123456789",
        page_name="Test Facebook Page",
    )

    return SimpleNamespace(
        id=TEST_ACCOUNT_ID,
        destination=PublishingDestination.FACEBOOK,
        facebook_config=config,
    )


def make_post(text: str = "Hello Facebook!") -> PreparedPost:
    return PreparedPost(
        source=Post(
            text=text,
            language=Language.ENGLISH,
        )
    )


def make_publisher(
    account=None,
    token: object = "page-secret-token",
):
    account = account if account is not None else make_account()

    credentials = Mock()
    credentials.get.return_value = token

    publishing_service = Mock()

    publisher = FacebookPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    return publisher, credentials, publishing_service


def test_successful_facebook_publication() -> None:
    publisher, credentials, service = make_publisher()

    publisher.publish(make_post())

    credentials.get.assert_called_once_with(
        FacebookCredentialKeys.page_access_token(
            publisher._account
        )
    )

    assert service.method_calls == [
        call.require_page_access(
            page_id="123456789",
            access_token="page-secret-token",
        ),
        call.publish_text(
            page_id="123456789",
            access_token="page-secret-token",
            message="Hello Facebook!",
        ),
    ]

def test_rejects_missing_facebook_configuration() -> None:
    account = make_account()
    account.facebook_config = None

    publisher, credentials, service = make_publisher(
        account=account,
    )

    with pytest.raises(
            PublisherNotConfiguredError,
            match="Facebook Page connection settings are incomplete",
    ):
        publisher.publish(make_post())

    credentials.get.assert_not_called()
    service.publish_text.assert_not_called()


def test_rejects_incomplete_facebook_configuration() -> None:
    account = make_account()
    account.facebook_config.is_complete.return_value = False

    publisher, credentials, service = make_publisher(
        account=account,
    )

    with pytest.raises(
            PublisherNotConfiguredError,
            match="Facebook Page connection settings are incomplete",
    ):
        publisher.publish(make_post())

    credentials.get.assert_not_called()
    service.publish_text.assert_not_called()


@pytest.mark.parametrize(
    "token",
    [None, "", "   ", 123, True, b"token", ["token"], {"token": "value"}],
)
def test_rejects_missing_facebook_access_token(token) -> None:
    publisher, credentials, service = make_publisher(
        token=token,
    )

    with pytest.raises(
        ValueError,
        match="Facebook Page access token is missing",
    ):
        publisher.publish(make_post())

    credentials.get.assert_called_once()
    service.publish_text.assert_not_called()


def make_image_attachment(tmp_path: Path) -> ImageAttachment:
    path = tmp_path / "photo.jpg"
    path.write_bytes(b"\xff\xd8test-image")
    return ImageAttachment(path=path)


def test_publishes_single_source_image(tmp_path: Path) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    post = PreparedPost(
        source=Post(
            text="Photo caption",
            language=Language.ENGLISH,
            images=(attachment,),
        )
    )

    publisher.publish(post)

    service.publish_photo.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachment=attachment,
        caption="Photo caption",
    )
    service.publish_text.assert_not_called()


def test_single_source_photo_returns_publication_receipt(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    service.publish_photo.return_value = "987654321"

    post = PreparedPost(
        source=Post(
            text="Photo receipt",
            language=Language.ENGLISH,
            images=(attachment,),
        )
    )

    receipt = publisher.publish(post)

    assert receipt == FacebookPhotoPublicationReceipt(
        account_id=TEST_ACCOUNT_ID,
        page_id="123456789",
        photo_id="987654321",
    )

    credentials.get.assert_called_once()

    service.publish_photo.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachment=attachment,
        caption="Photo receipt",
    )

    service.publish_text.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_single_prepared_photo_returns_publication_receipt(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    prepared_path = tmp_path / "prepared-photo.jpg"
    prepared_path.write_bytes(b"prepared-image")

    prepared = PreparedImage(
        source=attachment,
        destination=PublishingDestination.FACEBOOK,
        path=prepared_path,
    )

    service.publish_photo.return_value = "987654322"

    post = PreparedPost(
        source=Post(
            text="Prepared photo receipt",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        images=(prepared,),
    )

    receipt = publisher.publish(post)

    assert receipt == FacebookPhotoPublicationReceipt(
        account_id=TEST_ACCOUNT_ID,
        page_id="123456789",
        photo_id="987654322",
    )

    credentials.get.assert_called_once()

    service.publish_photo.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachment=ImageAttachment(path=prepared_path),
        caption="Prepared photo receipt",
    )

    service.get_photo_image_url.assert_not_called()


def test_text_publication_returns_no_photo_receipt() -> None:
    publisher, _, service = make_publisher()

    service.publish_text.return_value = "123456789_987654321"

    receipt = publisher.publish(make_post())

    assert receipt is None

    service.publish_text.assert_called_once()
    service.publish_photo.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_album_publication_returns_no_photo_receipt(
    tmp_path: Path,
) -> None:
    publisher, _, service = make_publisher()

    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second-photo.jpg"
    second_path.write_bytes(b"second-image")
    second = ImageAttachment(path=second_path)

    service.publish_multiple_photos.return_value = "987654323"

    post = PreparedPost(
        source=Post(
            text="Album receipt",
            language=Language.ENGLISH,
            images=(first, second),
        )
    )

    receipt = publisher.publish(post)

    assert receipt is None

    service.publish_multiple_photos.assert_called_once()
    service.publish_photo.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_photo_publication_receipt_is_immutable() -> None:
    receipt = FacebookPhotoPublicationReceipt(
        account_id=TEST_ACCOUNT_ID,
        page_id="123456789",
        photo_id="987654321",
    )

    with pytest.raises(FrozenInstanceError):
        setattr(receipt, "photo_id", "987654322")

    assert receipt.photo_id == "987654321"


def test_photo_publication_receipt_does_not_store_credentials() -> None:
    receipt = FacebookPhotoPublicationReceipt(
        account_id=TEST_ACCOUNT_ID,
        page_id="123456789",
        photo_id="987654321",
    )

    assert not hasattr(receipt, "access_token")
    assert not hasattr(receipt, "page_access_token")
    assert not hasattr(receipt, "image_url")
    assert not hasattr(receipt, "image_path")

def test_publishes_photo_without_caption(tmp_path: Path) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    post = PreparedPost(
        source=Post(
            text="",
            language=Language.ENGLISH,
            images=(attachment,),
        )
    )

    publisher.publish(post)

    assert service.publish_photo.call_args.kwargs["caption"] == ""
    service.publish_text.assert_not_called()


def test_publishes_prepared_facebook_image(tmp_path: Path) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    prepared = PreparedImage(
        source=attachment,
        destination=PublishingDestination.FACEBOOK,
        path=attachment.path,
    )

    post = PreparedPost(
        source=Post(
            text="Prepared photo",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        images=(prepared,),
    )

    publisher.publish(post)

    service.publish_photo.assert_called_once()
    assert (
        service.publish_photo.call_args.kwargs["attachment"].path
        == attachment.path
    )



def test_publishes_multiple_source_images(tmp_path: Path) -> None:
    publisher, credentials, service = make_publisher()
    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second.png"
    second_path.write_bytes(b"image-data")
    second = ImageAttachment(path=second_path)

    post = PreparedPost(
        source=Post(
            text="Two photos",
            language=Language.ENGLISH,
            images=(first, second),
        )
    )

    publisher.publish(post)

    credentials.get.assert_called_once_with(
        FacebookCredentialKeys.page_access_token(
            publisher._account
        )
    )

    service.publish_multiple_photos.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachments=(first, second),
        message="Two photos",
    )

    service.publish_photo.assert_not_called()
    service.publish_text.assert_not_called()


def test_rejects_prepared_image_for_other_destination(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    prepared = PreparedImage(
        source=attachment,
        destination=PublishingDestination.WORDPRESS,
        path=attachment.path,
    )

    post = PreparedPost(
        source=Post(
            text="Photo",
            language=Language.ENGLISH,
            images=(attachment,),
        ),
        images=(prepared,),
    )

    with pytest.raises(ValueError, match="not intended for Facebook"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_photo.assert_not_called()


def test_photo_publishing_error_propagates(tmp_path: Path) -> None:
    publisher, credentials, service = make_publisher()
    attachment = make_image_attachment(tmp_path)

    service.publish_photo.side_effect = RuntimeError(
        "Photo publishing failed."
    )

    post = PreparedPost(
        source=Post(
            text="Photo caption",
            language=Language.ENGLISH,
            images=(attachment,),
        )
    )

    with pytest.raises(RuntimeError, match="Photo publishing failed"):
        publisher.publish(post)

    service.publish_photo.assert_called_once()


def test_facebook_publisher_ignores_wordpress_tags() -> None:
    publisher, credentials, service = make_publisher()

    tags = (
        Tag(name="TestTag"),
        Tag(name="Nova Tag"),
    )

    post = PreparedPost(
        source=Post(
            text="Hello Facebook!",
            language=Language.ENGLISH,
            tags=tags,
        )
    )

    publisher.publish(post)

    credentials.get.assert_called_once_with(
        FacebookCredentialKeys.page_access_token(
            publisher._account
        )
    )

    assert service.method_calls == [
        call.require_page_access(
            page_id="123456789",
            access_token="page-secret-token",
        ),
        call.publish_text(
            page_id="123456789",
            access_token="page-secret-token",
            message="Hello Facebook!",
        ),
    ]

    assert post.source.tags == tags

@pytest.mark.parametrize("text", ["", " ", "   \t\n"])
def test_rejects_empty_facebook_post_text(text: str) -> None:
    publisher, credentials, service = make_publisher()

    with pytest.raises(
        ValueError,
        match="Facebook post text is required",
    ):
        publisher.publish(make_post(text=text))

    credentials.get.assert_not_called()
    service.publish_text.assert_not_called()


def test_propagates_facebook_publishing_error() -> None:
    publisher, credentials, service = make_publisher()

    service.publish_text.side_effect = RuntimeError(
        "Facebook publishing failed."
    )

    with pytest.raises(
        RuntimeError,
        match="Facebook publishing failed",
    ):
        publisher.publish(make_post())

    credentials.get.assert_called_once()
    service.publish_text.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        message="Hello Facebook!",
    )

def test_rejects_non_facebook_account() -> None:
    account = make_account()
    account.destination = PublishingDestination.WORDPRESS

    with pytest.raises(
        ValueError,
        match="A Facebook account is required",
    ):
        make_publisher(account=account)


def test_publishes_multiple_prepared_facebook_images(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first = make_image_attachment(tmp_path)
    second_path = tmp_path / "second.jpg"
    second_path.write_bytes(b"source-image")
    second = ImageAttachment(path=second_path)

    prepared_first_path = tmp_path / "prepared-first.jpg"
    prepared_second_path = tmp_path / "prepared-second.jpg"

    prepared_first_path.write_bytes(b"prepared-first-image")
    prepared_second_path.write_bytes(b"prepared-second-image")

    prepared_first = PreparedImage(
        source=first,
        destination=PublishingDestination.FACEBOOK,
        path=prepared_first_path,
    )
    prepared_second = PreparedImage(
        source=second,
        destination=PublishingDestination.FACEBOOK,
        path=prepared_second_path,
    )

    post = PreparedPost(
        source=Post(
            text="Prepared album",
            language=Language.ENGLISH,
            images=(first, second),
        ),
        images=(prepared_first, prepared_second),
    )

    publisher.publish(post)

    service.publish_multiple_photos.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachments=(
            ImageAttachment(path=prepared_first_path),
            ImageAttachment(path=prepared_second_path),
        ),
        message="Prepared album",
    )
    service.publish_photo.assert_not_called()
    service.publish_text.assert_not_called()
    credentials.get.assert_called_once()


def test_rejects_mismatched_prepared_image_count(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second.jpg"
    second_path.write_bytes(b"source-second-image")
    second = ImageAttachment(path=second_path)

    prepared = PreparedImage(
        source=first,
        destination=PublishingDestination.FACEBOOK,
        path=first.path,
    )

    post = PreparedPost(
        source=Post(
            text="Album",
            language=Language.ENGLISH,
            images=(first, second),
        ),
        images=(prepared,),
    )

    with pytest.raises(ValueError, match="count does not match"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_multiple_photos.assert_not_called()


def test_rejects_prepared_images_in_wrong_order(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second.jpg"
    second_path.write_bytes(b"source-second-image")
    second = ImageAttachment(path=second_path)

    prepared_first = PreparedImage(
        source=second,
        destination=PublishingDestination.FACEBOOK,
        path=second.path,
    )
    prepared_second = PreparedImage(
        source=first,
        destination=PublishingDestination.FACEBOOK,
        path=first.path,
    )

    post = PreparedPost(
        source=Post(
            text="Album",
            language=Language.ENGLISH,
            images=(first, second),
        ),
        images=(prepared_first, prepared_second),
    )

    with pytest.raises(ValueError, match="inconsistent"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_multiple_photos.assert_not_called()


def test_rejects_missing_prepared_image_before_credentials(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()
    source = make_image_attachment(tmp_path)

    missing_path = tmp_path / "missing-prepared.jpg"

    prepared = PreparedImage(
        source=source,
        destination=PublishingDestination.FACEBOOK,
        path=missing_path,
    )

    post = PreparedPost(
        source=Post(
            text="Missing prepared image",
            language=Language.ENGLISH,
            images=(source,),
        ),
        images=(prepared,),
    )

    with pytest.raises(ValueError, match="Image file does not exist"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.publish_text.assert_not_called()


def test_rejects_wrong_destination_in_multiple_prepared_images(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second.jpg"
    second_path.write_bytes(b"second-image")
    second = ImageAttachment(path=second_path)

    prepared_first = PreparedImage(
        source=first,
        destination=PublishingDestination.FACEBOOK,
        path=first.path,
    )
    prepared_second = PreparedImage(
        source=second,
        destination=PublishingDestination.WORDPRESS,
        path=second.path,
    )

    post = PreparedPost(
        source=Post(
            text="Mixed destinations",
            language=Language.ENGLISH,
            images=(first, second),
        ),
        images=(prepared_first, prepared_second),
    )

    with pytest.raises(ValueError, match="not intended for Facebook"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.publish_text.assert_not_called()


def test_rejects_missing_second_prepared_image_without_publishing(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first = make_image_attachment(tmp_path)

    second_path = tmp_path / "second.jpg"
    second_path.write_bytes(b"second-source")
    second = ImageAttachment(path=second_path)

    prepared_first = PreparedImage(
        source=first,
        destination=PublishingDestination.FACEBOOK,
        path=first.path,
    )
    prepared_second = PreparedImage(
        source=second,
        destination=PublishingDestination.FACEBOOK,
        path=tmp_path / "missing-second-prepared.jpg",
    )

    post = PreparedPost(
        source=Post(
            text="Two prepared images",
            language=Language.ENGLISH,
            images=(first, second),
        ),
        images=(prepared_first, prepared_second),
    )

    with pytest.raises(ValueError, match="Image file does not exist"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.publish_text.assert_not_called()


@pytest.mark.parametrize("image_count", [2, 10])
def test_publishes_album_at_supported_boundaries(
    tmp_path: Path,
    image_count: int,
) -> None:
    publisher, credentials, service = make_publisher()

    attachments = []

    for index in range(image_count):
        path = tmp_path / f"photo-{index}.jpg"
        path.write_bytes(b"test-image")
        attachments.append(ImageAttachment(path=path))

    post = PreparedPost(
        source=Post(
            text="Album boundary",
            language=Language.ENGLISH,
            images=tuple(attachments),
        )
    )

    publisher.publish(post)

    service.publish_multiple_photos.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachments=tuple(attachments),
        message="Album boundary",
    )

    credentials.get.assert_called_once()
    service.publish_photo.assert_not_called()
    service.publish_text.assert_not_called()


@pytest.mark.parametrize("image_count", [11, 12])
def test_rejects_oversized_album_without_publishing(
    tmp_path: Path,
    image_count: int,
) -> None:
    publisher, credentials, service = make_publisher()

    attachments = []

    for index in range(image_count):
        path = tmp_path / f"photo-{index}.jpg"
        path.write_bytes(b"test-image")
        attachments.append(ImageAttachment(path=path))

    post = PreparedPost(
        source=Post(
            text="Oversized album",
            language=Language.ENGLISH,
            images=tuple(attachments),
        )
    )

    with pytest.raises(ValueError, match="2 to 10"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_text.assert_not_called()


def test_multiple_photo_publishing_error_propagates(
    tmp_path: Path,
) -> None:
    publisher, credentials, service = make_publisher()

    first_path = tmp_path / "first.jpg"
    second_path = tmp_path / "second.jpg"

    first_path.write_bytes(b"first-image")
    second_path.write_bytes(b"second-image")

    first = ImageAttachment(path=first_path)
    second = ImageAttachment(path=second_path)

    service.publish_multiple_photos.side_effect = RuntimeError(
        "Album publishing failed."
    )

    post = PreparedPost(
        source=Post(
            text="Failed album",
            language=Language.ENGLISH,
            images=(first, second),
        )
    )

    with pytest.raises(
        RuntimeError,
        match="Album publishing failed",
    ):
        publisher.publish(post)

    credentials.get.assert_called_once()
    service.publish_multiple_photos.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachments=(first, second),
        message="Failed album",
    )
    service.publish_photo.assert_not_called()
    service.publish_text.assert_not_called()

@pytest.mark.parametrize("image_count", [0, 1, 2])
@pytest.mark.parametrize(
    "error",
    [
        FacebookApiError(
            message="Expired token",
            code=190,
        ),
        FacebookApiError(
            message="Network unavailable",
            is_transient=True,
        ),
        FacebookPageAccessError("Page identity mismatch"),
    ],
)
def test_failed_preflight_prevents_all_publication(
    tmp_path: Path,
    image_count: int,
    error: Exception,
) -> None:
    publisher, credentials, service = make_publisher()
    service.require_page_access.side_effect = error

    attachments = []

    for index in range(image_count):
        path = tmp_path / f"photo-{index}.jpg"
        path.write_bytes(b"test-image")
        attachments.append(ImageAttachment(path=path))

    post = PreparedPost(
        source=Post(
            text="Test post",
            language=Language.ENGLISH,
            images=tuple(attachments),
        )
    )

    with pytest.raises(type(error)) as caught:
        publisher.publish(post)

    assert caught.value is error

    credentials.get.assert_called_once()

    service.require_page_access.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
    )

    service.publish_text.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()

@pytest.mark.parametrize(
    "image_count",
    [0, 1, 2],
)
def test_publishes_rich_text_as_plain_text(
    tmp_path,
    image_count,
):
    publisher, _, service = make_publisher()

    attachments = []

    for index in range(image_count):
        path = tmp_path / f"photo-{index}.jpg"
        path.write_bytes(b"image-data")

        attachments.append(
            ImageAttachment(path=path)
        )

    service.publish_photo.return_value = "987654321"

    document = RichTextDocument(
        plain_text="First\nSecond\nWebsite",
        html=(
            "<body>"
            "<ul><li><b>First</b></li>"
            "<li>Second</li></ul>"
            '<p><a href="https://example.com">'
            "Website</a></p>"
            "</body>"
        ),
    )

    post = PreparedPost(
        source=Post(
            text=document.plain_text,
            language=Language.ENGLISH,
            images=tuple(attachments),
            rich_text=document,
        ),
    )

    publisher.publish(post)

    expected = (
        "• First\n"
        "• Second\n"
        "Website (https://example.com)"
    )

    service.require_page_access.assert_called_once()

    if image_count == 0:
        service.publish_text.assert_called_once_with(
            page_id="123456789",
            access_token="page-secret-token",
            message=expected,
        )

        service.publish_photo.assert_not_called()
        service.publish_multiple_photos.assert_not_called()

    elif image_count == 1:
        service.publish_photo.assert_called_once_with(
            page_id="123456789",
            access_token="page-secret-token",
            attachment=attachments[0],
            caption=expected,
        )

        service.publish_text.assert_not_called()
        service.publish_multiple_photos.assert_not_called()

    else:
        service.publish_multiple_photos.assert_called_once_with(
            page_id="123456789",
            access_token="page-secret-token",
            attachments=tuple(attachments),
            message=expected,
        )

        service.publish_photo.assert_not_called()
        service.publish_text.assert_not_called()


@pytest.mark.parametrize(
    "html",
    [
        "<body><p>Different text</p></body>",
        "<body><p>Unclosed paragraph</body>",
        "<body><script>alert(1)</script></body>",
    ],
)
def test_rejects_invalid_rich_text_before_publication(html):
    publisher, credentials, service = make_publisher()

    document = RichTextDocument(
        plain_text="Hello Facebook!",
        html=html,
    )

    post = PreparedPost(
        source=Post(
            text=document.plain_text,
            language=Language.ENGLISH,
            rich_text=document,
        ),
    )

    with pytest.raises(ValueError):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.require_page_access.assert_not_called()
    service.publish_text.assert_not_called()
    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()


def test_preserve_empty_rich_text_photo_caption(tmp_path):
    publisher, _, service = make_publisher()

    attachment = make_image_attachment(tmp_path)

    service.publish_photo.return_value = "987654321"

    document = RichTextDocument(
        plain_text="",
        html="<body><p><br /></p></body>",
    )

    post = PreparedPost(
        source=Post(
            text="",
            language=Language.ENGLISH,
            images=(attachment,),
            rich_text=document,
        ),
    )

    publisher.publish(post)

    service.publish_photo.assert_called_once_with(
        page_id="123456789",
        access_token="page-secret-token",
        attachment=attachment,
        caption="",
    )