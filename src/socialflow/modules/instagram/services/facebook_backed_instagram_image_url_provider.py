
"""Provide Instagram image URLs using already published Facebook photos."""

from pathlib import Path

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.facebook.models.facebook_photo_publication_receipt import (
    FacebookPhotoPublicationReceipt,
)
from socialflow.modules.facebook.services.facebook_cdn_url_validator import (
    is_trusted_facebook_cdn_url,
)
from socialflow.modules.facebook.services.facebook_publishing_service import (
    FacebookPublishingService,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)


class FacebookBackedInstagramImageUrlProvider(
    InstagramImageUrlProvider,
):
    """Retrieve an existing Facebook photo URL for Instagram publishing."""

    def __init__(
        self,
        account: Account,
        receipt: FacebookPhotoPublicationReceipt,
        credential_store: CredentialStore,
        publishing_service: FacebookPublishingService,
        image_path: Path,
    ) -> None:
        if account.destination is not PublishingDestination.FACEBOOK:
            raise ValueError("A Facebook account is required.")

        config = account.facebook_config

        if config is None or not config.is_complete():
            raise ValueError(
                "Facebook Page connection settings are incomplete."
            )

        config = config.normalized()

        if receipt.account_id != account.id:
            raise ValueError(
                "Facebook photo receipt belongs to a different account."
            )

        if receipt.page_id != config.page_id:
            raise ValueError(
                "Facebook photo receipt belongs to a different Page."
            )

        if (
            not isinstance(receipt.photo_id, str)
            or not receipt.photo_id.isascii()
            or not receipt.photo_id.isdecimal()
        ):
            raise ValueError("Invalid Facebook photo receipt ID.")

        if not isinstance(image_path, Path):
            raise ValueError("A valid Instagram image path is required.")

        self._account = account
        self._receipt = receipt
        self._credential_store = credential_store
        self._publishing_service = publishing_service
        self._image_path = image_path

    def get_public_url(self, image_path: Path) -> str:
        """Return the trusted URL of the previously published Facebook photo."""

        if image_path != self._image_path:
            raise ValueError(
                "Image path does not match the Facebook photo publication."
            )

        token = self._credential_store.get(
            FacebookCredentialKeys.page_access_token(self._account)
        )

        if not isinstance(token, str) or not token.strip():
            raise ValueError(
                "Facebook Page access token is missing."
            )

        image_url = self._publishing_service.get_photo_image_url(
            photo_id=self._receipt.photo_id,
            access_token=token,
        )

        if not is_trusted_facebook_cdn_url(image_url):
            raise ValueError(
                "Facebook did not return a trusted image URL."
            )

        return image_url
