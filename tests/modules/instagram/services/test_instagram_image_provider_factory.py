from pathlib import Path
from typing import cast
from unittest.mock import Mock
from uuid import UUID
import pytest


from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.instagram.services.facebook_backed_instagram_image_url_provider import (
    FacebookBackedInstagramImageUrlProvider,
)
from socialflow.modules.instagram.services.instagram_image_provider_config import (
    InstagramImageProviderConfig,
    InstagramImageProviderType,
)
from socialflow.modules.instagram.services.instagram_image_provider_factory import (
    InstagramImageProviderFactory,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)


def test_factory_rejects_unconfigured_provider() -> None:
    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig()

    with pytest.raises(
        ValueError,
        match="not configured",
    ):
        factory.create(config)


@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_factory_rejects_unavailable_backend(
    provider_type: InstagramImageProviderType,
) -> None:
    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=provider_type,
    )

    with pytest.raises(
        ValueError,
        match="not available",
    ):
        factory.create(config)


def test_factory_returns_registered_external_provider() -> None:
    provider = Mock()

    factory = InstagramImageProviderFactory(
        providers={
            InstagramImageProviderType.EXTERNAL_HOSTING: provider,
        },
    )

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.EXTERNAL_HOSTING,
    )

    assert factory.create(config) is provider


def test_factory_returns_registered_self_hosted_provider() -> None:
    provider = Mock()

    factory = InstagramImageProviderFactory(
        providers={
            InstagramImageProviderType.SELF_HOSTED: provider,
        },
    )

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.SELF_HOSTED,
    )

    assert factory.create(config) is provider


def test_factory_rejects_unconfigured_provider_before_lookup() -> None:
    factory = InstagramImageProviderFactory()

    with pytest.raises(
        ValueError,
        match="not configured",
    ):
        factory.create(InstagramImageProviderConfig())


def test_factory_rejects_invalid_provider_object() -> None:
    with pytest.raises(
        ValueError,
        match="invalid",
    ):
        InstagramImageProviderFactory(
            providers={
                InstagramImageProviderType.EXTERNAL_HOSTING: cast(
                    InstagramImageUrlProvider,
                    object(),
                ),
            },
        )


def test_factory_copies_provider_registrations() -> None:
    original_provider = Mock()
    replacement_provider = Mock()

    providers = {
        InstagramImageProviderType.EXTERNAL_HOSTING: original_provider,
    }

    factory = InstagramImageProviderFactory(
        providers=providers,
    )

    providers[
        InstagramImageProviderType.EXTERNAL_HOSTING
    ] = replacement_provider

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.EXTERNAL_HOSTING,
    )

    assert factory.create(config) is original_provider


def test_factory_rejects_invalid_registration_key() -> None:
    provider = Mock()

    with pytest.raises(
        ValueError,
        match="provider type",
    ):
        InstagramImageProviderFactory(
            providers={
                cast(
                    InstagramImageProviderType,
                    "unknown",
                ): provider,
            },
        )


def make_facebook_publication_dependencies(
    tmp_path: Path,
):
    account_id = AccountId(
        UUID("12345678-1234-5678-1234-567812345678")
    )

    account = Mock(spec=Account)
    account.id = account_id
    account.destination = PublishingDestination.FACEBOOK

    facebook_config = Mock()
    facebook_config.is_complete.return_value = True
    facebook_config.normalized.return_value = facebook_config
    facebook_config.page_id = "123456789"

    account.facebook_config = facebook_config

    receipt = FacebookPhotoPublicationReceipt(
        account_id=account_id,
        page_id="123456789",
        photo_id="987654321",
    )

    credentials = Mock(spec=CredentialStore)
    credentials.get.return_value = "test-page-access-token"

    service = Mock(spec=FacebookPublishingService)
    service.get_photo_image_url.return_value = (
        "https://scontent.fbcdn.net/photo.jpg?signature=test"
    )

    image_path = tmp_path / "instagram-photo.jpg"
    image_path.write_bytes(b"prepared-image")

    return account, receipt, credentials, service, image_path


def test_factory_rejects_static_facebook_backed_registration() -> None:
    provider = Mock(spec=InstagramImageUrlProvider)

    with pytest.raises(
        ValueError,
        match="publication context",
    ):
        InstagramImageProviderFactory(
            providers={
                InstagramImageProviderType.FACEBOOK_BACKED: provider,
            },
        )


def test_factory_requires_context_for_facebook_backed_provider() -> None:
    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    with pytest.raises(
        ValueError,
        match="publication context",
    ):
        factory.create(config)


def test_factory_creates_facebook_backed_provider_for_publication(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    provider = factory.create_for_publication(
        config=config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    assert isinstance(
        provider,
        FacebookBackedInstagramImageUrlProvider,
    )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()

    assert provider.get_public_url(image_path) == (
        "https://scontent.fbcdn.net/photo.jpg?signature=test"
    )

    service.get_photo_image_url.assert_called_once_with(
        photo_id="987654321",
        access_token="test-page-access-token",
    )


@pytest.mark.parametrize(
    "provider_type",
    [
        InstagramImageProviderType.UNCONFIGURED,
        InstagramImageProviderType.EXTERNAL_HOSTING,
        InstagramImageProviderType.SELF_HOSTED,
    ],
)
def test_factory_rejects_non_facebook_publication_context(
    tmp_path: Path,
    provider_type: InstagramImageProviderType,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=provider_type,
    )

    with pytest.raises(
        ValueError,
        match="Facebook-backed",
    ):
        factory.create_for_publication(
            config=config,
            account=account,
            receipt=receipt,
            credential_store=credentials,
            publishing_service=service,
            image_path=image_path,
        )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_factory_creates_distinct_publication_provider_instances(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    first_provider = factory.create_for_publication(
        config=config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    second_provider = factory.create_for_publication(
        config=config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    assert first_provider is not second_provider

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_factory_isolates_separate_publication_operations(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    second_account = Mock(spec=Account)
    second_account.id = AccountId(
        UUID("87654321-4321-8765-4321-876543218765")
    )
    second_account.destination = PublishingDestination.FACEBOOK

    second_config = Mock()
    second_config.is_complete.return_value = True
    second_config.normalized.return_value = second_config
    second_config.page_id = "222222222"

    second_account.facebook_config = second_config

    second_receipt = FacebookPhotoPublicationReceipt(
        account_id=second_account.id,
        page_id="222222222",
        photo_id="333333333",
    )

    second_credentials = Mock(spec=CredentialStore)
    second_credentials.get.return_value = "second-page-access-token"

    second_service = Mock(spec=FacebookPublishingService)
    second_service.get_photo_image_url.return_value = (
        "https://scontent.fbcdn.net/second.jpg?signature=second"
    )

    second_image_path = tmp_path / "second-instagram-photo.jpg"
    second_image_path.write_bytes(b"second-prepared-image")

    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    first_provider = factory.create_for_publication(
        config=config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    second_provider = factory.create_for_publication(
        config=config,
        account=second_account,
        receipt=second_receipt,
        credential_store=second_credentials,
        publishing_service=second_service,
        image_path=second_image_path,
    )

    assert first_provider is not second_provider

    credentials.get.assert_not_called()
    second_credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()
    second_service.get_photo_image_url.assert_not_called()

    assert second_provider.get_public_url(second_image_path) == (
        "https://scontent.fbcdn.net/second.jpg?signature=second"
    )

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()

    assert first_provider.get_public_url(image_path) == (
        "https://scontent.fbcdn.net/photo.jpg?signature=test"
    )

    service.get_photo_image_url.assert_called_once_with(
        photo_id="987654321",
        access_token="test-page-access-token",
    )

    second_service.get_photo_image_url.assert_called_once_with(
        photo_id="333333333",
        access_token="second-page-access-token",
    )

    credentials.get.assert_called_once()
    second_credentials.get.assert_called_once()


def test_factory_publication_provider_rejects_unrelated_image_path(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    factory = InstagramImageProviderFactory()

    config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    provider = factory.create_for_publication(
        config=config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    unrelated_path = tmp_path / "unrelated-photo.jpg"
    unrelated_path.write_bytes(b"unrelated-image")

    with pytest.raises(
        ValueError,
        match="Image path does not match",
    ):
        provider.get_public_url(unrelated_path)

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()


def test_factory_publication_creation_preserves_reusable_providers(
    tmp_path: Path,
) -> None:
    account, receipt, credentials, service, image_path = (
        make_facebook_publication_dependencies(tmp_path)
    )

    external_provider = Mock(spec=InstagramImageUrlProvider)
    self_hosted_provider = Mock(spec=InstagramImageUrlProvider)

    factory = InstagramImageProviderFactory(
        providers={
            InstagramImageProviderType.EXTERNAL_HOSTING: (
                external_provider
            ),
            InstagramImageProviderType.SELF_HOSTED: (
                self_hosted_provider
            ),
        },
    )

    facebook_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.FACEBOOK_BACKED,
    )

    external_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.EXTERNAL_HOSTING,
    )

    self_hosted_config = InstagramImageProviderConfig(
        provider_type=InstagramImageProviderType.SELF_HOSTED,
    )

    provider = factory.create_for_publication(
        config=facebook_config,
        account=account,
        receipt=receipt,
        credential_store=credentials,
        publishing_service=service,
        image_path=image_path,
    )

    assert isinstance(
        provider,
        FacebookBackedInstagramImageUrlProvider,
    )

    assert factory.create(external_config) is external_provider
    assert factory.create(self_hosted_config) is self_hosted_provider

    with pytest.raises(
        ValueError,
        match="publication context",
    ):
        factory.create(facebook_config)

    credentials.get.assert_not_called()
    service.get_photo_image_url.assert_not_called()
    external_provider.get_public_url.assert_not_called()
    self_hosted_provider.get_public_url.assert_not_called()


def test_factory_rejects_unconfigured_registration() -> None:
    provider = Mock()

    with pytest.raises(
        ValueError,
        match="unconfigured",
    ):
        InstagramImageProviderFactory(
            providers={
                InstagramImageProviderType.UNCONFIGURED: provider,
            },
        )
