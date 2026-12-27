import pytest

from socialflow.core.destination import PublishingDestination

from socialflow.application.destination_preview_service import (
    build_destination_content_preview,
)
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.wordpress.mappers.wordpress_rich_text_renderer import (
    render_wordpress_post_content,
)


def test_wordpress_preview_preserves_plain_content() -> None:
    post = Post(
        text="SocialFlow Čćžšđ",
        language=Language.CROATIAN,
        title="  My article  ",
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.WORDPRESS,
    )

    assert preview.destination is (
        PublishingDestination.WORDPRESS
    )

    assert preview.content == post.text
    assert preview.title == "My article"
    assert not preview.is_html
    assert not preview.converted_to_plain_text
    assert preview.caption_limit is None


def test_wordpress_preview_preserves_rich_text() -> None:
    post = Post(
        text="Important news",
        language=Language.ENGLISH,
        title="SocialFlow",
        rich_text=RichTextDocument(
            plain_text="Important news",
            html=(
                "<body>"
                "<p><strong>Important</strong> news</p>"
                "</body>"
            ),
        ),
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.WORDPRESS,
    )

    assert preview.is_html

    assert preview.content == (
        render_wordpress_post_content(post)
    )

    assert "<strong>Important</strong>" in (
        preview.content
    )

    assert "<!-- wp:paragraph -->" in preview.content


def test_legacy_wordpress_content_is_not_marked_as_safe_html() -> None:
    post = Post(
        text="<img src='example.png'>",
        language=Language.ENGLISH,
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.WORDPRESS,
    )

    assert preview.content == post.text
    assert not preview.is_html


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_social_preview_converts_rich_text_to_plain_text(
    destination: PublishingDestination,
) -> None:
    post = Post(
        text="Bold\nItalic",
        language=Language.ENGLISH,
        rich_text=RichTextDocument(
            plain_text="Bold\nItalic",
            html=(
                "<body><ul>"
                "<li><strong>Bold</strong></li>"
                "<li><em>Italic</em></li>"
                "</ul></body>"
            ),
        ),
    )

    preview = build_destination_content_preview(
        post,
        destination,
    )

    assert preview.content == "• Bold\n• Italic"
    assert preview.converted_to_plain_text
    assert not preview.is_html
    assert preview.title == ""


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_social_preview_preserves_plain_text(
    destination: PublishingDestination,
) -> None:
    post = Post(
        text="Hello Čćžšđ\nWelcome.",
        language=Language.CROATIAN,
    )

    preview = build_destination_content_preview(
        post,
        destination,
    )

    assert preview.content == post.text
    assert not preview.converted_to_plain_text

    assert preview.character_count == len(
        post.text
    )


@pytest.mark.parametrize(
    ("length", "has_error"),
    [
        (0, False),
        (2199, False),
        (2200, False),
        (2201, True),
    ],
)
def test_instagram_preview_reports_caption_limit(
    length: int,
    has_error: bool,
) -> None:
    post = Post(
        text="A" * length,
        language=Language.ENGLISH,
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.INSTAGRAM,
    )

    assert preview.caption_limit == 2200
    assert preview.character_count == length

    assert (
        preview.caption_error is not None
    ) is has_error


def test_instagram_preview_counts_converted_links() -> None:
    text = "Visit our website."

    post = Post(
        text=text,
        language=Language.ENGLISH,
        rich_text=RichTextDocument(
            plain_text=text,
            html=(
                '<body><p>Visit <a href="https://example.com">'
                "our website</a>.</p></body>"
            ),
        ),
    )

    preview = build_destination_content_preview(
        post,
        PublishingDestination.INSTAGRAM,
    )

    expected = (
        "Visit our website (https://example.com)."
    )

    assert preview.content == expected

    assert preview.character_count == len(
        expected
    )

    assert preview.character_count > len(
        post.text
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_preview_rejects_mismatched_rich_text(
    destination: PublishingDestination,
) -> None:
    post = Post(
        text="Original text",
        language=Language.ENGLISH,
        rich_text=RichTextDocument(
            plain_text="Original text",
            html=(
                "<body><p>Different text</p></body>"
            ),
        ),
    )

    with pytest.raises(
        ValueError,
        match="does not match",
    ):
        build_destination_content_preview(
            post,
            destination,
        )