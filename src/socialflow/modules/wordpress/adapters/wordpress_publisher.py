import logging
from html import escape
from http.client import HTTPException
from socialflow.modules.wordpress.api.wordpress_site_url_validator import (
    validate_wordpress_site_url,
)

from socialflow.application.credentials.credential_store import CredentialStore
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)
from socialflow.modules.posts.services.prepared_post import PreparedPost
from socialflow.modules.posts.services.publisher import Publisher
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.wordpress_credential_keys import WordPressCredentialKeys
from socialflow.modules.wordpress.api.wordpress_post_client import WordPressPostClient
from socialflow.modules.wordpress.api.wordpress_tag_client import (
    WordPressTagClient,
)
from socialflow.modules.wordpress.adapters.wordpress_tag_resolver import (
    WordPressTagResolver,
)
from socialflow.modules.wordpress.mappers.wordpress_rich_text_renderer import (
    render_wordpress_post_content,
)


logger = logging.getLogger(__name__)
class WordPressPublisher(Publisher):
    """Publish posts and images using a configured WordPress account."""

    def __init__(
        self,
        account: Account,
        credential_store: CredentialStore,
        post_client: WordPressPostClient,
        tag_client: WordPressTagClient | None = None,
        tag_resolver: WordPressTagResolver | None = None,
    ) -> None:
        if account.destination is not PublishingDestination.WORDPRESS:
            raise ValueError("A WordPress account is required.")

        self._account = account
        self._credential_store = credential_store
        self._post_client = post_client
        self._tag_client = tag_client
        self._tag_resolver = tag_resolver or WordPressTagResolver()

    def publish(self, post: PreparedPost) -> None:
        config = self._account.wordpress_config

        if config is None or not config.is_complete():
            raise ValueError("WordPress connection settings are incomplete.")

        config = config.normalized()

        try:
            validate_wordpress_site_url(config.site_url)
        except ValueError:
            raise ValueError(
                "A valid HTTPS WordPress site URL is required."
            ) from None

        if post.source.tags and self._tag_client is None:
            raise ValueError(
                "WordPress tag client is required when publishing tags."
            )

        if post.source.images and not post.images:
            raise ValueError("WordPress images must be prepared before publishing.")

        if not post.source.text.strip():
            raise ValueError("WordPress post text is required.")

        if not post.source.title.strip():
            raise ValueError("WordPress post title is required.")

        content = render_wordpress_post_content(
            post.source
        )

        password = self._credential_store.get(
            WordPressCredentialKeys.application_password(self._account)
        )

        if not password:
            raise ValueError("WordPress application password is missing.")

        tag_ids: tuple[int, ...] = ()

        if post.source.tags:
            assert self._tag_client is not None

            remote_tags = self._tag_client.list_tags(
                site_url=config.site_url,
                username=config.username,
                application_password=password,
            )

            tag_ids = self._tag_resolver.resolve(
                selected_tags=post.source.tags,
                remote_tags=remote_tags,
            )
        uploaded_media_ids: list[int] = []

        try:
            for image in post.images:
                media = self._post_client.upload_media(
                    site_url=config.site_url,
                    username=config.username,
                    application_password=password,
                    image_path=image.path,
                )

                uploaded_media_ids.append(media.media_id)

                escaped_url = escape(media.source_url, quote=True)

                content += (
                    f'\n\n<!-- wp:image {{"id":{media.media_id}}} -->'
                    f'\n<figure class="wp-block-image">'
                    f'<img src="{escaped_url}" '
                    f'class="wp-image-{media.media_id}" />'
                    f'\n</figure>'
                    f'\n<!-- /wp:image -->'
                )

        except Exception:
            for media_id in reversed(uploaded_media_ids):
                try:
                    self._post_client.delete_media(
                        site_url=config.site_url,
                        username=config.username,
                        application_password=password,
                        media_id=media_id,
                    )
                except (OSError, RuntimeError, ValueError) as error:
                    logger.error(
                        "Failed to delete WordPress media %s: %s",
                        media_id,
                        type(error).__name__,
                    )

            raise

        # Keep final publication outside the media cleanup block.
        # Uploaded media may belong to a successfully created post.
        try:
            status = self._post_client.create_post(
                site_url=config.site_url,
                username=config.username,
                application_password=password,
                content=content,
                tags=tag_ids,
                title=post.source.title.strip(),
                categories=post.source.category_ids,
            )
        except (OSError, HTTPException):
            raise PublicationOutcomeUnknownError(
                "WordPress publication could not be confirmed."
            ) from None

        if type(status) is not int:
            raise PublicationOutcomeUnknownError(
                "WordPress returned an invalid publication status."
            )

        if status == 201:
            return

        if 400 <= status < 500 and status != 408:
            raise RuntimeError(
                f"WordPress publishing failed (HTTP {status})."
            )

        raise PublicationOutcomeUnknownError(
            "WordPress publication could not be confirmed."
        )
