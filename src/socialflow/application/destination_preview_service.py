from socialflow.core.destination import PublishingDestination

from socialflow.modules.posts.models.destination_content_preview import (
    DestinationContentPreview,
)
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.services.rich_text_plain_renderer import (
    render_post_plain_text,
)
from socialflow.modules.wordpress.mappers.wordpress_rich_text_renderer import (
    render_wordpress_post_content,
)
from socialflow.modules.instagram.services.instagram_caption_validator import (
    MAX_INSTAGRAM_CAPTION_LENGTH,
    validate_instagram_caption,
)


def build_destination_content_preview(
    post: Post,
    destination: PublishingDestination,
) -> DestinationContentPreview:
    """Prepare an offline preview using the publishing renderers."""
    if destination is PublishingDestination.WORDPRESS:
        return DestinationContentPreview(
            destination=destination,
            validation_warnings=_build_validation_warnings(
                post,
                destination,
            ),
            content=render_wordpress_post_content(post),
            title=post.title.strip(),
            is_html=post.rich_text is not None,
            images=post.images,
        )

    if destination not in (
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ):
        raise ValueError(
            "Unsupported preview destination."
        )

    content = render_post_plain_text(post)

    caption_limit = None
    caption_error = None

    if destination is PublishingDestination.INSTAGRAM:
        caption_limit = MAX_INSTAGRAM_CAPTION_LENGTH

        try:
            validate_instagram_caption(content)

        except ValueError as error:
            caption_error = str(error)

    return DestinationContentPreview(
        destination=destination,
        validation_warnings=_build_validation_warnings(
            post,
            destination,
        ),
        content=content,
        converted_to_plain_text=(
            post.rich_text is not None
        ),
        caption_limit=caption_limit,
        caption_error=caption_error,
        images=post.images,
    )


def _build_validation_warnings(
    post: Post,
    destination: PublishingDestination,
) -> tuple[str, ...]:
    """Return local content warnings for a destination preview."""
    warnings: list[str] = []

    if destination is PublishingDestination.WORDPRESS:
        if not post.title.strip():
            warnings.append(
                "WordPress requires a post title."
            )

        if not post.text.strip():
            warnings.append(
                "WordPress requires post content."
            )

    elif destination is PublishingDestination.FACEBOOK:
        if not post.text.strip() and not post.images:
            warnings.append(
                "Facebook requires text or at least one image."
            )

        if len(post.images) > 10:
            warnings.append(
                "SocialFlow supports a maximum of "
                "10 images per Facebook post."
            )

    elif destination is PublishingDestination.INSTAGRAM:
        if not post.images:
            warnings.append(
                "Instagram publishing requires one image."
            )

        elif len(post.images) > 1:
            warnings.append(
                "SocialFlow currently supports only "
                "one image per Instagram post."
            )

    return tuple(warnings)