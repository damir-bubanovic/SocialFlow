from unittest.mock import Mock, call

import pytest
from pathlib import Path

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.prepared_post import (
    PreparedPost,
)
from socialflow.modules.instagram.adapters.instagram_publisher import (
    InstagramPublisher,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)
from socialflow.modules.posts.models.tag import Tag


def make_instagram_account() -> Account:
    return Account(
        name="Test Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="17841400000000000",
            username="test_account",
        ),
    )


def test_instagram_publisher_accepts_instagram_account() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    assert publisher._account is account
    assert publisher._credential_store is credentials
    assert publisher._publishing_service is publishing_service


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
    ],
)
def test_instagram_publisher_rejects_other_destinations(
    destination: PublishingDestination,
) -> None:
    account = Account(
        name="Wrong destination",
        destination=destination,
    )

    credentials = Mock()
    publishing_service = Mock()

    with pytest.raises(
        ValueError,
        match="Instagram account is required",
    ):
        InstagramPublisher(
            account=account,
            credential_store=credentials,
            publishing_service=publishing_service,
        )

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_missing_configuration() -> None:
    account = Account(
        name="Instagram without configuration",
        destination=PublishingDestination.INSTAGRAM,
    )
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    with pytest.raises(
        PublisherNotConfiguredError,
        match="Instagram",
    ):
        publisher.publish(Mock())

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


@pytest.mark.parametrize(
    "instagram_user_id",
    [
        "",
        " ",
        "\t\n",
        "me",
        "example_account",
        "123abc",
        "123/456",
        "123?fields=id",
        "123#fragment",
        "123 456",
        "123\n456",
        "+123456",
        "-123456",
        "123.456",
        "１２３４５６",
        "١٢٣٤٥٦",
        "²",
    ],
)
def test_instagram_publisher_rejects_incomplete_configuration(
    instagram_user_id: str,
) -> None:
    account = Account(
        name="Incomplete Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id=instagram_user_id,
            username="test_account",
        ),
    )
    credentials = Mock()
    publishing_service = Mock()
    image_url_provider = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    with pytest.raises(
        PublisherNotConfiguredError,
        match="Instagram account connection settings are incomplete",
    ):
        publisher.publish(Mock())

    credentials.get.assert_not_called()
    image_url_provider.get_public_url.assert_not_called()
    publishing_service.publish_image.assert_not_called()


@pytest.mark.parametrize(
    "token",
    [None, "", " ", "\t\n", 123, True, b"token", ["token"], {"token": "value"}],
)
def test_instagram_publisher_rejects_missing_access_token(
    token: object,
) -> None:
    account = make_instagram_account()
    credentials = Mock()
    credentials.get.return_value = token
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    post = Mock(
        source=Mock(
            rich_text=None,
            text="",
        )
    )
    post.source.tags = ()
    post.source.images = (Mock(),)
    post.images = ()

    with pytest.raises(
            InstagramAccountAccessError,
            match="access token",
    ):
        publisher.publish(post)

    credentials.get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(account)
    )
    publishing_service.require_account_access.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_retrieves_account_access_token() -> None:
    account = make_instagram_account()
    credentials = Mock()
    credentials.get.return_value = "test-access-token"
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (Mock(),)
    post.images = ()

    with pytest.raises(
            PublisherNotConfiguredError,
            match="image URL provider",
    ):
        publisher.publish(post)

    credentials.get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(account)
    )
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_text_only_post_before_credentials() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = ()
    post.images = ()

    with pytest.raises(ValueError, match="image"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_multiple_images_before_credentials() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (Mock(), Mock())
    post.images = ()

    with pytest.raises(ValueError, match="exactly one image"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_ignores_wordpress_tags(
    tmp_path,
) -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://images.example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    image_path = tmp_path / "photo.jpg"
    image_path.write_bytes(b"image-data")

    tags = (
        Tag(name="TestTag"),
        Tag(name="Nova Tag"),
    )

    post = PreparedPost(
        source=Post(
            text="Instagram test caption",
            language=Language.ENGLISH,
            images=(
                ImageAttachment(path=image_path),
            ),
            tags=tags,
        )
    )

    publisher.publish(post)

    credentials.get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(
            account
        )
    )

    image_url_provider.get_public_url.assert_called_once_with(
        image_path
    )

    assert publishing_service.method_calls == [
        call.require_account_access(
            instagram_user_id="17841400000000000",
            access_token="valid-access-token",
        ),
        call.publish_image(
            instagram_user_id="17841400000000000",
            access_token="valid-access-token",
            image_url="https://images.example.com/photo.jpg",
            caption="Instagram test caption",
        ),
    ]

    assert post.source.tags == tags


def test_instagram_publisher_rejects_prepared_image_count_mismatch() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    source_image = Mock()

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = (Mock(), Mock())

    with pytest.raises(ValueError, match="prepared image count"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_inconsistent_prepared_image() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    source_image = Mock()
    prepared_image = Mock()
    prepared_image.source = Mock()
    prepared_image.destination = PublishingDestination.INSTAGRAM

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = (prepared_image,)

    with pytest.raises(ValueError, match="inconsistent"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_prepared_image_for_other_destination() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    source_image = Mock()
    prepared_image = Mock()
    prepared_image.source = source_image
    prepared_image.destination = PublishingDestination.FACEBOOK

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = (prepared_image,)

    with pytest.raises(ValueError, match="Instagram"):
        publisher.publish(post)

    credentials.get.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_accepts_image_url_provider() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()
    image_url_provider = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    assert publisher._image_url_provider is image_url_provider


def test_instagram_publisher_constructor_does_not_access_credentials_or_host_images() -> None:
    account = make_instagram_account()
    credentials = Mock()
    publishing_service = Mock()
    image_url_provider = Mock()

    InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    credentials.get.assert_not_called()
    image_url_provider.get_public_url.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_other_destination_with_image_url_provider() -> None:
    account = Account(
        name="Test Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    credentials = Mock()
    publishing_service = Mock()
    image_url_provider = Mock()

    with pytest.raises(ValueError, match="Instagram account"):
        InstagramPublisher(
            account=account,
            credential_store=credentials,
            publishing_service=publishing_service,
            image_url_provider=image_url_provider,
        )

    credentials.get.assert_not_called()
    image_url_provider.get_public_url.assert_not_called()
    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_rejects_missing_image_url_provider() -> None:
    account = make_instagram_account()
    credentials = Mock()
    credentials.get.return_value = "valid-access-token"
    publishing_service = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
    )

    source_image = Mock()
    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    with pytest.raises(
        PublisherNotConfiguredError,
        match="image URL provider",
    ):
        publisher.publish(post)

    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_resolves_source_image_path() -> None:
    account = make_instagram_account()
    credentials = Mock()
    credentials.get.return_value = "valid-access-token"
    publishing_service = Mock()
    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )
    publishing_service.publish_image.assert_called_once()


def test_instagram_publisher_propagates_image_url_provider_failure() -> None:
    account = make_instagram_account()
    credentials = Mock()
    credentials.get.return_value = "valid-access-token"
    publishing_service = Mock()
    image_url_provider = Mock()
    image_url_provider.get_public_url.side_effect = RuntimeError(
        "Image hosting failed."
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    with pytest.raises(RuntimeError, match="Image hosting failed"):
        publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )
    publishing_service.publish_image.assert_not_called()


@pytest.mark.parametrize(
    "public_url",
    [
        "",
        "   ",
        "http://example.com/photo.jpg",
        "not-a-url",
        "https://",
                "https://example.com@localhost/photo.jpg",
        "https://localhost/photo.jpg",
        "https://example.com:/photo.jpg",
        "https://example.com/photo.jpg#",
        "https://example.com/photo\n.jpg",
        "https://example.com/photo\r.jpg",
        "https://example.com/photo\t.jpg",
        "https://example.com/photo\x00.jpg",
        "https://example.com/photo\x7f.jpg",
        "https://example.com/my photo.jpg",
        "https://example.com/photo\u00a0.jpg",
        "https://example.com\\evil/photo.jpg",
        "https://example%2ecom/photo.jpg",
        "https://example.com/photo%.jpg",
        "https://example.com/photo.jpg%2",
        "https://example.com/photo%GG.jpg",
        "https://example.com/photo.jpg?signature=%GG",
    ],
)
def test_instagram_publisher_rejects_invalid_public_image_url(
    public_url: str,
) -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = public_url

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    with pytest.raises(ValueError, match="public HTTPS"):
        publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )

    publishing_service.publish_image.assert_not_called()


def test_instagram_publisher_accepts_valid_public_https_url() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://images.example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )

    publishing_service.publish_image.assert_called_once()


def test_instagram_publisher_delegates_image_to_publishing_service() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://images.example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Instagram test caption"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    publisher.publish(post)

    credentials.get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )

    publishing_service.publish_image.assert_called_once_with(
        instagram_user_id=account.instagram_config.instagram_user_id,
        access_token="valid-access-token",
        image_url="https://images.example.com/photo.jpg",
        caption="Instagram test caption",
    )


def test_instagram_publisher_propagates_publishing_service_failure() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()
    publishing_service.publish_image.side_effect = RuntimeError(
        "Instagram publishing failed."
    )

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://images.example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Instagram test caption"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    with pytest.raises(
        RuntimeError,
        match="Instagram publishing failed",
    ):
        publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        source_image.path
    )

    publishing_service.publish_image.assert_called_once_with(
        instagram_user_id=account.instagram_config.instagram_user_id,
        access_token="valid-access-token",
        image_url="https://images.example.com/photo.jpg",
        caption="Instagram test caption",
    )


def test_instagram_publisher_uses_prepared_image_path() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://images.example.com/prepared-photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/original-photo.png")

    prepared_image = Mock()
    prepared_image.source = source_image
    prepared_image.destination = PublishingDestination.INSTAGRAM
    prepared_image.path = Path("/tmp/prepared-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Prepared Instagram photo"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = (prepared_image,)

    publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        prepared_image.path
    )

    publishing_service.publish_image.assert_called_once_with(
        instagram_user_id=account.instagram_config.instagram_user_id,
        access_token="valid-access-token",
        image_url="https://images.example.com/prepared-photo.jpg",
        caption="Prepared Instagram photo",
    )


def test_instagram_publisher_does_not_fallback_after_prepared_image_failure() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "valid-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.side_effect = RuntimeError(
        "Prepared image hosting failed."
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/original-photo.png")

    prepared_image = Mock()
    prepared_image.source = source_image
    prepared_image.destination = PublishingDestination.INSTAGRAM
    prepared_image.path = Path("/tmp/prepared-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Prepared Instagram photo"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = (prepared_image,)

    with pytest.raises(
        RuntimeError,
        match="Prepared image hosting failed",
    ):
        publisher.publish(post)

    image_url_provider.get_public_url.assert_called_once_with(
        prepared_image.path
    )

    publishing_service.publish_image.assert_not_called()

@pytest.mark.parametrize(
    "error",
    [
        InstagramApiError(
            message="Expired access token",
            code=190,
        ),
        InstagramApiError(
            message="Permission denied",
            code=10,
        ),
        InstagramApiError(
            message="Permission denied",
            code=200,
        ),
        InstagramApiError(
            message="Temporary network failure",
            is_transient=True,
        ),
        InstagramAccountAccessError(
            "Instagram account identity mismatch."
        ),
    ],
)
def test_failed_preflight_prevents_instagram_publication(
    error: Exception,
) -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "test-access-token"

    publishing_service = Mock()
    publishing_service.require_account_access.side_effect = error

    image_url_provider = Mock()

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Instagram test caption"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    with pytest.raises(type(error)) as caught:
        publisher.publish(post)

    assert caught.value is error

    credentials.get.assert_called_once_with(
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    publishing_service.require_account_access.assert_called_once_with(
        instagram_user_id="17841400000000000",
        access_token="test-access-token",
    )

    image_url_provider.get_public_url.assert_not_called()
    publishing_service.publish_image.assert_not_called()

def test_instagram_preflight_runs_before_hosting_and_publication() -> None:
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "test-access-token"

    publishing_service = Mock()

    image_url_provider = Mock()
    image_url_provider.get_public_url.return_value = (
        "https://example.com/photo.jpg"
    )

    operations = Mock()
    operations.attach_mock(credentials, "credentials")
    operations.attach_mock(publishing_service, "publishing_service")
    operations.attach_mock(image_url_provider, "image_url_provider")

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=publishing_service,
        image_url_provider=image_url_provider,
    )

    source_image = Mock()
    source_image.path = Path("/tmp/instagram-photo.jpg")

    post = Mock(source=Mock(rich_text=None, text=""))
    post.source.text = "Instagram test caption"
    post.source.tags = ()
    post.source.images = (source_image,)
    post.images = ()

    publisher.publish(post)

    assert operations.mock_calls == [
        call.credentials.get(
            InstagramCredentialKeys.identity_bound_access_token(account)
        ),
        call.publishing_service.require_account_access(
            instagram_user_id="17841400000000000",
            access_token="test-access-token",
        ),
        call.image_url_provider.get_public_url(
            source_image.path,
        ),
        call.publishing_service.publish_image(
            instagram_user_id="17841400000000000",
            access_token="test-access-token",
            image_url="https://example.com/photo.jpg",
            caption="Instagram test caption",
        ),
    ]

def test_instagram_publisher_converts_rich_text(tmp_path):
    account = make_instagram_account()

    credentials = Mock()
    credentials.get.return_value = "test-token"

    service = Mock()

    provider = Mock()
    provider.get_public_url.return_value = (
        "https://example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=account,
        credential_store=credentials,
        publishing_service=service,
        image_url_provider=provider,
    )

    path = tmp_path / "photo.jpg"
    path.write_bytes(b"image-data")

    document = RichTextDocument(
        plain_text="First\nSecond\nWebsite",
        html=(
            "<body>"
            "<ul><li>First</li><li>Second</li></ul>"
            '<p><a href="https://example.com">'
            "Website</a></p>"
            "</body>"
        ),
    )

    post = PreparedPost(
        source=Post(
            text=document.plain_text,
            language=Language.ENGLISH,
            images=(ImageAttachment(path=path),),
            rich_text=document,
        ),
    )

    publisher.publish(post)

    service.publish_image.assert_called_once_with(
        instagram_user_id="17841400000000000",
        access_token="test-token",
        image_url="https://example.com/photo.jpg",
        caption=(
            "• First\n"
            "• Second\n"
            "Website (https://example.com)"
        ),
    )


@pytest.mark.parametrize(
    "text_length",
    [2199, 2200],
)
def test_reject_caption_that_exceeds_limit_after_conversion(
    tmp_path,
    text_length,
):
    credentials = Mock()
    service = Mock()
    provider = Mock()

    publisher = InstagramPublisher(
        account=make_instagram_account(),
        credential_store=credentials,
        publishing_service=service,
        image_url_provider=provider,
    )

    path = tmp_path / "photo.jpg"
    path.write_bytes(b"image-data")

    text = "a" * text_length

    document = RichTextDocument(
        plain_text=text,
        html=f"<body><ul><li>{text}</li></ul></body>",
    )

    post = PreparedPost(
        source=Post(
            text=text,
            language=Language.ENGLISH,
            images=(ImageAttachment(path=path),),
            rich_text=document,
        ),
    )

    with pytest.raises(
        ValueError,
        match="maximum of 2200 characters",
    ):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.require_account_access.assert_not_called()
    provider.get_public_url.assert_not_called()
    service.publish_image.assert_not_called()


def test_accept_converted_caption_at_exact_limit(tmp_path):
    credentials = Mock()
    credentials.get.return_value = "test-token"

    service = Mock()

    provider = Mock()
    provider.get_public_url.return_value = (
        "https://example.com/photo.jpg"
    )

    publisher = InstagramPublisher(
        account=make_instagram_account(),
        credential_store=credentials,
        publishing_service=service,
        image_url_provider=provider,
    )

    path = tmp_path / "photo.jpg"
    path.write_bytes(b"image-data")

    text = "a" * 2198

    document = RichTextDocument(
        plain_text=text,
        html=f"<body><ul><li>{text}</li></ul></body>",
    )

    post = PreparedPost(
        source=Post(
            text=text,
            language=Language.ENGLISH,
            images=(ImageAttachment(path=path),),
            rich_text=document,
        ),
    )

    publisher.publish(post)

    caption = service.publish_image.call_args.kwargs[
        "caption"
    ]

    assert caption == f"• {text}"
    assert len(caption) == 2200


def test_reject_invalid_rich_text_before_instagram_operations(
    tmp_path,
):
    credentials = Mock()
    service = Mock()
    provider = Mock()

    publisher = InstagramPublisher(
        account=make_instagram_account(),
        credential_store=credentials,
        publishing_service=service,
        image_url_provider=provider,
    )

    path = tmp_path / "photo.jpg"
    path.write_bytes(b"image-data")

    document = RichTextDocument(
        plain_text="Original caption",
        html="<body><p>Different caption</p></body>",
    )

    post = PreparedPost(
        source=Post(
            text=document.plain_text,
            language=Language.ENGLISH,
            images=(ImageAttachment(path=path),),
            rich_text=document,
        ),
    )

    with pytest.raises(
        ValueError,
        match="does not match",
    ):
        publisher.publish(post)

    credentials.get.assert_not_called()
    service.require_account_access.assert_not_called()
    provider.get_public_url.assert_not_called()
    service.publish_image.assert_not_called()