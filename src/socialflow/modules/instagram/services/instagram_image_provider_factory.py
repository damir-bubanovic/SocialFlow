
from collections.abc import Mapping
from pathlib import Path

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.modules.accounts.models.account import Account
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
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)


class InstagramImageProviderFactory:
    """Resolve reusable and operation-scoped Instagram image URL providers."""

    def __init__(
        self,
        providers: Mapping[
            InstagramImageProviderType,
            InstagramImageUrlProvider,
        ] | None = None,
    ) -> None:
        self._providers = dict(providers or {})

        for provider_type, provider in self._providers.items():
            if not isinstance(
                provider_type,
                InstagramImageProviderType,
            ):
                raise ValueError(
                    "Invalid Instagram image provider type."
                )

            if provider_type is InstagramImageProviderType.UNCONFIGURED:
                raise ValueError(
                    "Cannot register an unconfigured Instagram image provider."
                )

            if provider_type is InstagramImageProviderType.FACEBOOK_BACKED:
                raise ValueError(
                    "Facebook-backed image providers require publication context."
                )

            if not callable(
                getattr(provider, "get_public_url", None)
            ):
                raise ValueError(
                    "invalid Instagram image URL provider."
                )

    def create(
        self,
        config: InstagramImageProviderConfig,
    ) -> InstagramImageUrlProvider:
        """Return the reusable provider selected by the configuration.

        Raises:
            ValueError: If no provider is configured, its backend
                has not been registered, or publication context is required.
        """
        provider_type = config.provider_type

        if provider_type is InstagramImageProviderType.UNCONFIGURED:
            raise ValueError(
                "Instagram image URL provider is not configured."
            )

        if config.requires_publication_context():
            raise ValueError(
                "Facebook-backed image providers require publication context."
            )

        provider = self._providers.get(provider_type)

        if provider is None:
            raise ValueError(
                "Instagram image URL provider backend is not available."
            )

        return provider

    @staticmethod
    def create_for_publication(
            *,
        config: InstagramImageProviderConfig,
        account: Account,
        receipt: FacebookPhotoPublicationReceipt,
        credential_store: CredentialStore,
        publishing_service: FacebookPublishingService,
        image_path: Path,
    ) -> InstagramImageUrlProvider:
        """Create an operation-scoped Facebook-backed image URL provider."""

        if not config.requires_publication_context():
            raise ValueError(
                "Publication context requires a Facebook-backed image provider."
            )

        return FacebookBackedInstagramImageUrlProvider(
            account=account,
            receipt=receipt,
            credential_store=credential_store,
            publishing_service=publishing_service,
            image_path=image_path,
        )
