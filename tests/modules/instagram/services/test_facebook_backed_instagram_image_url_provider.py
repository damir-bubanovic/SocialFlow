
from pathlib import Path
from unittest.mock import Mock
from uuid import UUID

import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.instagram.services import (
    facebook_backed_instagram_image_url_provider as provider_module,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)


ACCOUNT_ID = AccountId(
    UUID("12345678-1234-5678-1234-567812345678")
)

OTHER_ACCOUNT_ID = AccountId(
    UUID("87654321-4321-8765-4321-876543218765")
)

PAGE_ID = "123456789"
PHOTO_ID = "987654321"
ACCESS_TOKEN = "test-facebook-page-token"

SIGNED_IMAGE_URL = (
    "https://scontent.fbcdn.net/photo.jpg"
    "?signature=abc%2F123&expires=123456"
)


def make_dependencies(tmp_path: Path):
    account = Mock(spec=Account)
    account.id = ACCOUNT_ID
    account.destination = PublishingDestination.FACEBOOK

    config = Mock()
    config.is_complete.return_value = True
    config.normalized.return_value = config
    config.page_id = PAGE_ID

    account.facebook_config = config

    receipt = FacebookPhotoPublicationReceipt(
        account_id=ACCOUNT_ID,
        page_id=PAGE_ID,
        photo_id=PHOTO_ID,
    )

    credentials = Mock(spec=CredentialStore)
    credentials.get.return_value = ACCESS_TOKEN

    service = Mock(spec=FacebookPublishingService)
    service.get_photo_image_url.return_value = SIGNED_IMAGE_URL

    image_path = tmp_path / "instagram-photo.jpg"
    image_path.write_bytes(b"prepared-image")

    return account, receipt, credentials, service, image_path


def make_provider(
    account: Account,
    receipt: FacebookPhotoPublicationReceipt,
    credentials: CredentialStore,
    service: FacebookPublishingService,
    image_path: Path,
) -> InstagramImageUrlProvider:
    return provider_module.FacebookBackedInstagramImageUrlProvider(
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )


def test_provider_implements_instagram_image_url_contract(
    tmp_path: Path,
) -> None:
    dependencies = make_dependencies(tmp_path)

    provider = make_provider(*dependencies)

    assert isinstance(provider, InstagramImageUrlProvider)


def test_returns_existing_facebook_photo_url(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    result = provider.get_public_url(image_path)

    assert result == SIGNED_IMAGE_URL

    credentials.get.assert_called_once_with(
        FacebookCredentialKeys.page_access_token(account)
    )

    service.get_photo_image_url.assert_called_once_with(
        photo_id=PHOTO_ID,
        access_token=ACCESS_TOKEN,
    )

    service.publish_photo.assert_not_called()
    service.publish_multiple_photos.assert_not_called()
    service.publish_text.assert_not_called()
    service.delete_unpublished_photo.assert_not_called()


def test_rejects_non_facebook_account(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    account.destination = PublishingDestination.INSTAGRAM

    with pytest.raises(ValueError):
        make_provider(
            account, receipt, credentials, service, image_path
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_rejects_receipt_for_different_account(
    tmp_path: Path,
) -> None:
    account, _, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=OTHER_ACCOUNT_ID,
        page_id=PAGE_ID,
        photo_id=PHOTO_ID,
    )

    with pytest.raises(ValueError):
        make_provider(
            account, receipt, credentials, service, image_path
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_rejects_receipt_for_different_page(
    tmp_path: Path,
) -> None:
    account, _, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=ACCOUNT_ID,
        page_id="111111111",
        photo_id=PHOTO_ID,
    )

    with pytest.raises(ValueError):
        make_provider(
            account, receipt, credentials, service, image_path
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


@pytest.mark.parametrize("missing_config", [True, False])
def test_rejects_invalid_facebook_configuration(
    tmp_path: Path,
    missing_config: bool,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    if missing_config:
        account.facebook_config = None
    else:
        account.facebook_config.is_complete.return_value = False

    with pytest.raises(ValueError):
        make_provider(
            account, receipt, credentials, service, image_path
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


@pytest.mark.parametrize(
    "photo_id",
    ["", " ", "abc", "123/456", "123_456", "１２３"],
)
def test_rejects_invalid_receipt_photo_id(
    tmp_path: Path,
    photo_id: str,
) -> None:
    account, _, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    receipt = FacebookPhotoPublicationReceipt(
        account_id=ACCOUNT_ID,
        page_id=PAGE_ID,
        photo_id=photo_id,
    )

    with pytest.raises(ValueError):
        make_provider(
            account, receipt, credentials, service, image_path
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_rejects_unrelated_image_path(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    unrelated_path = tmp_path / "unrelated-photo.jpg"
    unrelated_path.write_bytes(b"unrelated-image")

    with pytest.raises(ValueError):
        provider.get_public_url(unrelated_path)

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


@pytest.mark.parametrize("token", [None, "", "   "])
def test_rejects_missing_facebook_access_token(
    tmp_path: Path,
    token: str | None,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    credentials.get.return_value = token

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    with pytest.raises(ValueError):
        provider.get_public_url(image_path)

    credentials.get.assert_called_once()
    service.get_photo_image_url.assert_not_called()


@pytest.mark.parametrize(
    "image_url",
    [
        None,
        "",
        "https://example.com/photo.jpg",
        "http://scontent.fbcdn.net/photo.jpg",
        "https://evilfbcdn.net/photo.jpg",
        "https://fbcdn.net.example.com/photo.jpg",
        "https://fbcdn.net/photo.jpg#fragment",
        "https://fbcdn.net:8443/photo.jpg",
    ],
)
def test_rejects_untrusted_returned_image_url(
    tmp_path: Path,
    image_url: str | None,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    service.get_photo_image_url.return_value = image_url

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    with pytest.raises(ValueError):
        provider.get_public_url(image_path)

    service.get_photo_image_url.assert_called_once()
    service.publish_photo.assert_not_called()
    service.delete_unpublished_photo.assert_not_called()


def test_propagates_facebook_photo_url_retrieval_error(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    error = RuntimeError("Facebook photo retrieval failed.")
    service.get_photo_image_url.side_effect = error

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    with pytest.raises(RuntimeError) as caught:
        provider.get_public_url(image_path)

    assert caught.value is error

    service.get_photo_image_url.assert_called_once()
    service.publish_photo.assert_not_called()
    service.delete_unpublished_photo.assert_not_called()


def test_does_not_expose_rejected_signed_url_in_error(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_dependencies(tmp_path)
    )

    unsafe_url = (
        "https://example.com/photo.jpg"
        "?signature=sensitive-value"
    )

    service.get_photo_image_url.return_value = unsafe_url

    provider = make_provider(
        account, receipt, credentials, service, image_path
    )

    with pytest.raises(ValueError) as caught:
        provider.get_public_url(image_path)

    assert unsafe_url not in str(caught.value)
    assert "sensitive-value" not in str(caught.value)
    assert ACCESS_TOKEN not in str(caught.value)
