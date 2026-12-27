import pytest

from PySide6.QtGui import QTextDocument

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_html_renderer import (
    render_rich_text_html,
)


def render_document(html: str) -> str:
    document = RichTextDocument(
        plain_text="Example",
        html=f"<body>{html}</body>",
    )

    return render_rich_text_html(document)


def test_render_paragraph():
    assert (
        render_document("<p>Hello world</p>")
        == "<p>Hello world</p>"
    )


def test_render_multiple_paragraphs():
    assert render_document(
        "<p>First</p>\n<p>Second</p>"
    ) == "<p>First</p>\n<p>Second</p>"


def test_render_formatted_paragraph():
    assert render_document(
        '<p><span style="font-weight:700;">'
        'Bold text</span></p>'
    ) == "<p><strong>Bold text</strong></p>"


@pytest.mark.parametrize("level", range(1, 7))
def test_render_heading(level):
    assert render_document(
        f"<h{level}>Heading</h{level}>"
    ) == f"<h{level}>Heading</h{level}>"


@pytest.mark.parametrize(
    "alignment",
    ["left", "center", "right", "justify"],
)
def test_render_paragraph_alignment(alignment):
    assert render_document(
        f'<p align="{alignment}">Text</p>'
    ) == (
        f'<p style="text-align:{alignment}">Text</p>'
    )


def test_render_heading_alignment():
    assert render_document(
        '<h2 style="text-align:center;">Heading</h2>'
    ) == (
        '<h2 style="text-align:center">Heading</h2>'
    )


def test_render_paragraph_level_formatting():
    result = render_document(
        '<p style="font-weight:700;">Text</p>'
    )

    assert result == "<p><strong>Text</strong></p>"


def test_render_empty_paragraph():
    assert (
        render_document("<p></p>")
        == "<p><br /></p>"
    )


def test_render_empty_qt_paragraph():
    assert render_document(
        '<p style="-qt-paragraph-type:empty;">'
        '<br /></p>'
    ) == "<p><br /></p>"


def test_render_empty_paragraph_between_paragraphs():
    assert render_document(
        "<p>First</p>"
        "<p></p>"
        "<p>Second</p>"
    ) == (
        "<p>First</p>\n"
        "<p><br /></p>\n"
        "<p>Second</p>"
    )


def test_render_line_break():
    assert render_document(
        "<p>First<br />Second</p>"
    ) == "<p>First<br />Second</p>"


@pytest.mark.parametrize("tag", ["ul", "ol"])
def test_render_list(tag):
    html = (
        f"<{tag}>"
        "<li>First</li>"
        "<li>Second</li>"
        f"</{tag}>"
    )

    assert render_document(html) == html


def test_render_formatted_list_item():
    assert render_document(
        '<ul><li style="font-weight:700;">'
        'First</li></ul>'
    ) == "<ul><li><strong>First</strong></li></ul>"


def test_render_list_inherited_formatting():
    assert render_document(
        '<ul style="font-weight:700;">'
        '<li>First</li>'
        '<li>Second</li>'
        '</ul>'
    ) == (
        "<ul>"
        "<li><strong>First</strong></li>"
        "<li><strong>Second</strong></li>"
        "</ul>"
    )


def test_render_nested_lists():
    html = (
        "<ul>"
        "<li>Parent"
        "<ol><li>Child</li></ol>"
        "</li>"
        "<li>Second</li>"
        "</ul>"
    )

    assert render_document(html) == html


def test_render_ordered_list_with_start():
    html = (
        '<ol start="5">'
        "<li>First</li>"
        "</ol>"
    )

    assert render_document(html) == html


@pytest.mark.parametrize(
    "start",
    ["0", "-1", "invalid", "99999999999"],
)
def test_ignore_invalid_list_start(start):
    assert render_document(
        f'<ol start="{start}">'
        "<li>First</li></ol>"
    ) == "<ol><li>First</li></ol>"


def test_ignore_whitespace_between_list_items():
    assert render_document(
        "<ul>\n"
        "<li>First</li>\n"
        "<li>Second</li>\n"
        "</ul>"
    ) == "<ul><li>First</li><li>Second</li></ul>"


def test_render_div_with_nested_paragraphs():
    html = (
        "<div>"
        "<p>First</p>"
        "<p>Second</p>"
        "</div>"
    )

    assert render_document(html) == html


def test_discard_qt_specific_layout_properties():
    assert render_document(
        '<p style="margin-top:12px;'
        '-qt-block-indent:0;'
        'text-indent:0px;">'
        'Text</p>'
    ) == "<p>Text</p>"


@pytest.mark.parametrize(
    "html",
    [
        "Unexpected text",
        "<span>Unexpected element</span>",
        "<li>Orphan item</li>",
        "<ul>Unexpected text</ul>",
        "<ul><p>Invalid item</p></ul>",
        "<p><ul><li>Invalid nesting</li></ul></p>",
    ],
)
def test_reject_invalid_block_structure(html):
    with pytest.raises(ValueError):
        render_document(html)


@pytest.mark.usefixtures("qapp")
def test_render_qt_generated_document():
    qt_document = QTextDocument()

    qt_document.setHtml(
        "<h2>Heading</h2>"
        '<p align="center">'
        "Hello <strong>world</strong>"
        "</p>"
        "<ul><li>First</li><li>Second</li></ul>"
    )

    document = RichTextDocument(
        plain_text=qt_document.toPlainText(),
        html=qt_document.toHtml(),
    )

    result = render_rich_text_html(document)

    assert "<h2" in result
    assert "Heading" in result
    assert "<p" in result
    assert "text-align:center" in result
    assert "<strong>world</strong>" in result
    assert "<ul" in result
    assert "<li" in result
    assert "First" in result
    assert "Second" in result

    assert "<html" not in result
    assert "<head" not in result
    assert "<body" not in result
    assert "-qt-" not in result
    assert "<!DOCTYPE" not in result