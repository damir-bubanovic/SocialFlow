import pytest

from PySide6.QtGui import QTextDocument

from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_plain_renderer import (
    render_post_plain_text,
    render_rich_text_plain_text,
)


def render_document(
    html: str,
    plain_text: str,
) -> str:
    document = RichTextDocument(
        plain_text=plain_text,
        html=f"<body>{html}</body>",
    )

    return render_rich_text_plain_text(document)


def test_preserve_original_plain_text():
    assert render_document(
        "<p>Hello world</p>",
        "Hello world",
    ) == "Hello world"


def test_remove_visual_formatting():
    assert render_document(
        "<p><strong>Hello</strong> "
        "<em>world</em></p>",
        "Hello world",
    ) == "Hello world"


def test_preserve_original_whitespace():
    assert render_document(
        "<p>First  paragraph</p>"
        "<p><br /></p>"
        "<p>Second paragraph</p>",
        "First  paragraph\n\nSecond paragraph",
    ) == "First  paragraph\n\nSecond paragraph"


def test_preserve_unicode():
    assert render_document(
        "<p>Čćžšđ &amp; tekst</p>",
        "Čćžšđ & tekst",
    ) == "Čćžšđ & tekst"


def test_render_bulleted_list():
    assert render_document(
        "<ul><li>First</li><li>Second</li></ul>",
        "First\nSecond",
    ) == "• First\n• Second"


def test_render_numbered_list():
    assert render_document(
        "<ol><li>First</li><li>Second</li></ol>",
        "First\nSecond",
    ) == "1. First\n2. Second"


def test_render_numbered_list_with_start():
    assert render_document(
        '<ol start="5">'
        "<li>First</li><li>Second</li>"
        "</ol>",
        "First\nSecond",
    ) == "5. First\n6. Second"


@pytest.mark.parametrize(
    "start",
    ["0", "-1", "invalid", "99999999999"],
)
def test_ignore_invalid_numbered_list_start(start):
    assert render_document(
        f'<ol start="{start}">'
        "<li>First</li></ol>",
        "First",
    ) == "1. First"


def test_render_nested_lists():
    result = render_document(
        "<ul>"
        "<li>Parent"
        "<ol><li>Child</li></ol>"
        "</li>"
        "<li>Second</li>"
        "</ul>",
        "Parent\nChild\nSecond",
    )

    assert result == (
        "• Parent\n"
        "  1. Child\n"
        "• Second"
    )


def test_render_multiline_list_item():
    assert render_document(
        "<ul><li>First<br />Second</li></ul>",
        "First\nSecond",
    ) == "• First\n  Second"


def test_render_formatted_list_item():
    assert render_document(
        "<ul><li><strong>Bold</strong></li>"
        "<li><em>Italic</em></li></ul>",
        "Bold\nItalic",
    ) == "• Bold\n• Italic"


def test_preserve_paragraphs_and_lists():
    result = render_document(
        "<h2>Heading</h2>"
        "<p>Introduction</p>"
        "<p><br /></p>"
        "<ul><li>First</li><li>Second</li></ul>"
        "<p>Conclusion</p>",
        "Heading\nIntroduction\n\nFirst\nSecond\nConclusion",
    )

    assert result == (
        "Heading\n"
        "Introduction\n\n"
        "• First\n"
        "• Second\n"
        "Conclusion"
    )


def test_append_hyperlink_destination():
    assert render_document(
        '<p>Visit <a href="https://example.com">'
        'our website</a>.</p>',
        "Visit our website.",
    ) == "Visit our website (https://example.com)."


def test_do_not_duplicate_visible_url():
    assert render_document(
        '<p><a href="https://example.com">'
        'https://example.com</a></p>',
        "https://example.com",
    ) == "https://example.com"


def test_preserve_link_query_parameters():
    assert render_document(
        '<p><a href="https://example.com/?a=1&amp;b=2">'
        'Website</a></p>',
        "Website",
    ) == "Website (https://example.com/?a=1&b=2)"


def test_preserve_link_inside_list():
    assert render_document(
        '<ul><li><a href="https://example.com">'
        'Website</a></li></ul>',
        "Website",
    ) == "• Website (https://example.com)"


@pytest.mark.parametrize(
    "address",
    [
        "javascript:alert(1)",
        "file:///tmp/test.html",
        "data:text/html,test",
        "ftp://example.com",
    ],
)
def test_ignore_invalid_hyperlink(address):
    assert render_document(
        f'<p><a href="{address}">Website</a></p>',
        "Website",
    ) == "Website"


def test_reject_mismatched_plain_text():
    with pytest.raises(
        ValueError,
        match="does not match",
    ):
        render_document(
            "<p>Different text</p>",
            "Original text",
        )


@pytest.mark.usefixtures("qapp")
def test_render_qt_generated_document():
    qt_document = QTextDocument()

    qt_document.setHtml(
        "<h2>Heading</h2>"
        "<p>Hello <strong>world</strong></p>"
        "<ul><li>First</li><li>Second</li></ul>"
    )

    document = RichTextDocument(
        plain_text=qt_document.toPlainText(),
        html=qt_document.toHtml(),
    )

    assert render_rich_text_plain_text(document) == (
        "Heading\n"
        "Hello world\n"
        "• First\n"
        "• Second"
    )

def test_render_post_without_rich_text():
    post = Post(
        text="First\n\nSecond  paragraph",
        language=Language.ENGLISH,
    )

    assert render_post_plain_text(post) == post.text


def test_render_post_with_rich_text():
    document = RichTextDocument(
        plain_text="First\nSecond",
        html=(
            "<body>"
            "<ul><li>First</li><li>Second</li></ul>"
            "</body>"
        ),
    )

    post = Post(
        text=document.plain_text,
        language=Language.ENGLISH,
        rich_text=document,
    )

    assert render_post_plain_text(post) == (
        "• First\n• Second"
    )

    assert post.text == "First\nSecond"
    assert post.rich_text == document