import ipaddress
from urllib.parse import urlsplit

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.core.https_media_url_validator import validate_https_media_url
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.instagram.auth.instagram_account_access import (
    InstagramAccountAccessError,
)
from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)
from socialflow.modules.instagram.services.instagram_image_url_provider import (
    InstagramImageUrlProvider,
)
from socialflow.modules.instagram.services.instagram_publishing_service import (
    InstagramPublishingService,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.posts.services.rich_text_plain_renderer import (
    render_post_plain_text,
)
from socialflow.modules.instagram.services.instagram_caption_validator import (
    validate_instagram_caption,
)


class InstagramPublisher(Publisher):
    """Publish prepared SocialFlow posts to an Instagram account."""


    def __init__(
        self,
        account: Account,
        credential_store: CredentialStore,
        publishing_service: InstagramPublishingService,
        image_url_provider: InstagramImageUrlProvider | None = None,
    ) -> None:
        if account.destination is not PublishingDestination.INSTAGRAM:
            raise ValueError("Instagram account is required.")

        self._account = account
        self._credential_store = credential_store
        self._publishing_service = publishing_service
        self._image_url_provider = image_url_provider


    def publish(self, post: PreparedPost) -> None:
        """Validate Instagram configuration, post input, and credentials."""
        config = self._account.instagram_config

        if config is None or not config.is_complete():
            raise PublisherNotConfiguredError(
                "Instagram account connection settings are incomplete."
            )

        if post.source.tags:
            raise ValueError(
                "Instagram tag publishing is not supported yet."
            )


        if len(post.source.images) != 1:
            raise ValueError(
                "Instagram publishing requires exactly one image."
            )

        if post.images:
            if len(post.images) != len(post.source.images):
                raise ValueError(
                    "Instagram prepared image count does not match source images."
                )

            for prepared, source in zip(
                post.images,
                post.source.images,
            ):
                if prepared.source != source:
                    raise ValueError(
                        "Instagram prepared image attachments are inconsistent."
                    )

                if (
                    prepared.destination
                    is not PublishingDestination.INSTAGRAM
                ):
                    raise ValueError(
                        "Prepared image is not intended for Instagram."
                    )

        caption = render_post_plain_text(
            post.source
        )

        validate_instagram_caption(caption)

        token = self._credential_store.get(

            InstagramCredentialKeys.identity_bound_access_token(
                self._account
            )
        )

        if not isinstance(token, str) or not token.strip():
            raise InstagramAccountAccessError(
                "Instagram access token is missing."
            )

        if self._image_url_provider is None:
            raise PublisherNotConfiguredError(
                "Instagram image URL provider is not configured."
            )

        self._publishing_service.require_account_access(
            instagram_user_id=config.instagram_user_id.strip(),
            access_token=token,
        )

        image_path = (
            post.images[0].path
            if post.images
            else post.source.images[0].path
        )

        image_url = self._image_url_provider.get_public_url(
            image_path
        )

        try:
            validate_https_media_url(image_url)

            parsed_url = urlsplit(image_url)
            hostname = parsed_url.hostname

            valid_url = (
                    parsed_url.scheme == "https"
                    and bool(hostname)
                    and parsed_url.port in (None, 443)
                    and "#" not in image_url
            )

            if valid_url and hostname:
                normalized_hostname = hostname.rstrip(".").lower()

                if (
                    normalized_hostname == "localhost"
                    or normalized_hostname.endswith(".localhost")
                ):
                    valid_url = False
                else:
                    try:
                        ip_address = ipaddress.ip_address(
                            normalized_hostname
                        )
                    except ValueError:
                        pass
                    else:
                        valid_url = ip_address.is_global

        except ValueError:
            valid_url = False

        if not valid_url:
            raise ValueError(
                "Instagram image URL must be a public HTTPS URL."
            )

        self._publishing_service.publish_image(
            instagram_user_id=config.instagram_user_id.strip(),
            access_token=token,
            image_url=image_url,
            caption=caption,
        )
