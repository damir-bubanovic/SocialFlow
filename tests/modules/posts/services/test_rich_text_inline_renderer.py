import pytest

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_formatting import (
    parse_rich_text_formatting,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    parse_rich_text_html,
)
from socialflow.modules.posts.services.rich_text_inline_renderer import (
    render_rich_text_inline,
)


def render_inline(html: str) -> str:
    document = RichTextDocument(
        plain_text="Example",
        html=f"<body>{html}</body>",
    )

    root = parse_rich_text_html(document)

    return render_rich_text_inline(root.children)


def test_render_plain_text():
    assert render_inline("Hello world") == "Hello world"


def test_render_unicode_and_escape_html():
    assert (
        render_inline("Čćžšđ &amp; &lt;tekst&gt;")
        == "Čćžšđ &amp; &lt;tekst&gt;"
    )


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("<b>Text</b>", "<strong>Text</strong>"),
        ("<strong>Text</strong>", "<strong>Text</strong>"),
        ("<i>Text</i>", "<em>Text</em>"),
        ("<em>Text</em>", "<em>Text</em>"),
        ("<u>Text</u>", "<u>Text</u>"),
        ("<s>Text</s>", "<s>Text</s>"),
        ("<strike>Text</strike>", "<s>Text</s>"),
        ("<del>Text</del>", "<s>Text</s>"),
    ],
)
def test_render_semantic_formatting(source, expected):
    assert render_inline(source) == expected


def test_render_combined_formatting():
    result = render_inline(
        '<span style="font-weight:700;'
        'font-style:italic;'
        'text-decoration:underline line-through;">'
        'Text</span>'
    )

    assert result == (
        "<s><u><em><strong>Text</strong></em></u></s>"
    )


def test_render_font_size():
    assert render_inline(
        '<span style="font-size:24pt;">Text</span>'
    ) == '<span style="font-size:24pt">Text</span>'


def test_render_font_family():
    result = render_inline(
        '<span style="font-family:Arial,sans-serif;">'
        'Text</span>'
    )

    assert result == (
        '<span style="font-family:&#x27;Arial&#x27;,sans-serif">'
        'Text</span>'
    )


def test_render_text_and_background_colors():
    result = render_inline(
        '<span style="color:#ff0000;'
        'background-color:#ffff00;">Text</span>'
    )

    assert result == (
        '<span style="color:#ff0000;'
        'background-color:#ffff00">Text</span>'
    )


def test_render_inherited_formatting():
    result = render_inline(
        "<strong>"
        "<em>Text</em>"
        "</strong>"
    )

    assert result == (
        "<em><strong>Text</strong></em>"
    )


def test_explicit_formatting_overrides_inherited_formatting():
    result = render_inline(
        "<strong>"
        '<span style="font-weight:400;">'
        "Normal"
        "</span>"
        "</strong>"
    )

    assert result == (
        '<span style="font-weight:400">Normal</span>'
    )


def test_explicit_underline_reset():
    result = render_inline(
        "<u>"
        '<span style="text-decoration:none;">'
        "Normal"
        "</span>"
        "</u>"
    )

    assert result == "Normal"


def test_render_line_break():
    assert (
        render_inline("First<br />Second")
        == "First<br />Second"
    )


def test_preserve_repeated_spaces():
    assert (
        render_inline("First   Second")
        == "First&nbsp;&nbsp;&nbsp;Second"
    )


def test_preserve_nonbreaking_space():
    assert (
        render_inline("First&nbsp;Second")
        == "First&nbsp;Second"
    )


def test_render_hyperlink():
    result = render_inline(
        '<a href="https://example.com">Website</a>'
    )

    assert result == (
        '<a href="https://example.com">Website</a>'
    )


def test_escape_hyperlink_attributes():
    result = render_inline(
        '<a href="https://example.com/?a=1&amp;b=2">'
        'Website</a>'
    )

    assert result == (
        '<a href="https://example.com/?a=1&amp;b=2">'
        'Website</a>'
    )


def test_preserve_formatting_inside_link():
    result = render_inline(
        '<a href="https://example.com">'
        "<strong>Website</strong>"
        "</a>"
    )

    assert result == (
        '<a href="https://example.com">'
        "<strong>Website</strong>"
        "</a>"
    )


@pytest.mark.parametrize(
    "address",
    [
        "javascript:alert(1)",
        "file:///tmp/test.html",
        "data:text/html,test",
        "ftp://example.com",
        "//example.com",
        "",
    ],
)
def test_remove_invalid_links_but_preserve_text(address):
    result = render_inline(
        f'<a href="{address}">Website</a>'
    )

    assert result == "Website"


def test_prevent_nested_hyperlinks():
    result = render_inline(
        '<a href="https://example.com">'
        '<a href="https://other.example">'
        "Website"
        "</a>"
        "</a>"
    )

    assert result == (
        '<a href="https://example.com">Website</a>'
    )


def test_discard_unsupported_css():
    result = render_inline(
        '<span style="position:absolute;'
        'background-image:url(example.com);'
        'font-weight:700;">'
        "Text</span>"
    )

    assert result == "<strong>Text</strong>"


def test_discard_unsupported_html_attributes():
    result = render_inline(
        '<span onclick="alert(1)" id="external">'
        "Text</span>"
    )

    assert result == "Text"


def test_render_with_parent_formatting():
    formatting = parse_rich_text_formatting(
        "font-weight:700;"
    )

    result = render_rich_text_inline(
        ["Heading"],
        formatting=formatting,
    )

    assert result == "<strong>Heading</strong>"


def test_reject_block_elements():
    with pytest.raises(ValueError):
        render_inline("<p>Paragraph</p>")