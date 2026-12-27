import pytest

from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)


def test_rich_text_document_preserves_content() -> None:
    document = RichTextDocument(
        plain_text="Hello SocialFlow",
        html="<p><strong>Hello SocialFlow</strong></p>",
    )

    assert document.plain_text == "Hello SocialFlow"
    assert document.html == (
        "<p><strong>Hello SocialFlow</strong></p>"
    )
    assert document.format_version == 1


def test_plain_text_post_remains_compatible() -> None:
    post = Post(
        text="Plain text",
        language=Language.ENGLISH,
    )

    assert post.rich_text is None
    assert post.has_content()


def test_post_preserves_rich_text_document() -> None:
    document = RichTextDocument(
        plain_text="Hello",
        html="<p><strong>Hello</strong></p>",
    )

    post = Post(
        text="Hello",
        language=Language.ENGLISH,
        rich_text=document,
    )

    assert post.rich_text == document
    assert post.text == "Hello"
    assert post.has_content()


def test_post_rejects_mismatched_plain_text() -> None:
    document = RichTextDocument(
        plain_text="Hello",
        html="<p>Hello</p>",
    )

    with pytest.raises(ValueError, match="does not match"):
        Post(
            text="Different text",
            language=Language.ENGLISH,
            rich_text=document,
        )


def test_empty_formatted_post_has_no_content() -> None:
    post = Post(
        text="",
        language=Language.ENGLISH,
        rich_text=RichTextDocument(
            plain_text="",
            html="<p></p>",
        ),
    )

    assert not post.has_content()


@pytest.mark.parametrize("version", [0, 2, -1, True, "1"])
def test_rich_text_rejects_unsupported_versions(version) -> None:
    with pytest.raises(ValueError, match="version"):
        RichTextDocument(
            plain_text="Hello",
            html="<p>Hello</p>",
            format_version=version,
        )


@pytest.mark.parametrize("html", ["", " ", None, 123])
def test_rich_text_rejects_invalid_html(html) -> None:
    with pytest.raises(ValueError, match="HTML"):
        RichTextDocument(
            plain_text="Hello",
            html=html,
        )