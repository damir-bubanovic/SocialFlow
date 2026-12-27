import pytest

from PySide6.QtGui import QTextDocument

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.wordpress.mappers.wordpress_rich_text_renderer import (
    render_wordpress_rich_text,
)


def render_document(html: str) -> str:
    document = RichTextDocument(
        plain_text="Example",
        html=f"<body>{html}</body>",
    )

    return render_wordpress_rich_text(document)


def test_render_gutenberg_paragraph():
    assert render_document(
        "<p>Hello world</p>"
    ) == (
        "<!-- wp:paragraph -->\n"
        "<p>Hello world</p>\n"
        "<!-- /wp:paragraph -->"
    )


def test_preserve_paragraph_formatting():
    result = render_document(
        "<p>Hello <strong>world</strong></p>"
    )

    assert result == (
        "<!-- wp:paragraph -->\n"
        "<p>Hello <strong>world</strong></p>\n"
        "<!-- /wp:paragraph -->"
    )


def test_render_default_heading():
    assert render_document(
        "<h2>Heading</h2>"
    ) == (
        "<!-- wp:heading -->\n"
        '<h2 class="wp-block-heading">Heading</h2>\n'
        "<!-- /wp:heading -->"
    )


@pytest.mark.parametrize("level", [1, 3, 4, 5, 6])
def test_render_heading_level(level):
    result = render_document(
        f"<h{level}>Heading</h{level}>"
    )

    assert result == (
        f'<!-- wp:heading {{"level":{level}}} -->\n'
        f'<h{level} class="wp-block-heading">'
        f'Heading</h{level}>\n'
        '<!-- /wp:heading -->'
    )


@pytest.mark.parametrize(
    "alignment",
    ["left", "center", "right"],
)
def test_render_paragraph_alignment(alignment):
    result = render_document(
        f'<p align="{alignment}">Text</p>'
    )

    assert result == (
        f'<!-- wp:paragraph {{"align":"{alignment}"}} -->\n'
        f'<p class="has-text-align-{alignment}">Text</p>\n'
        "<!-- /wp:paragraph -->"
    )


def test_render_heading_alignment():
    result = render_document(
        '<h2 align="center">Heading</h2>'
    )

    assert result == (
        '<!-- wp:heading {"textAlign":"center"} -->\n'
        '<h2 class="wp-block-heading has-text-align-center">'
        'Heading</h2>\n'
        '<!-- /wp:heading -->'
    )


def test_render_heading_level_and_alignment():
    result = render_document(
        '<h3 align="right">Heading</h3>'
    )

    assert result == (
        '<!-- wp:heading {"level":3,"textAlign":"right"} -->\n'
        '<h3 class="wp-block-heading has-text-align-right">'
        'Heading</h3>\n'
        '<!-- /wp:heading -->'
    )


def test_preserve_justified_paragraph():
    assert render_document(
        '<p align="justify">Text</p>'
    ) == (
        "<!-- wp:html -->\n"
        '<p style="text-align:justify">Text</p>\n'
        "<!-- /wp:html -->"
    )


def test_render_empty_paragraph():
    assert render_document(
        "<p></p>"
    ) == (
        "<!-- wp:paragraph -->\n"
        "<p><br /></p>\n"
        "<!-- /wp:paragraph -->"
    )


def test_render_multiple_blocks():
    result = render_document(
        "<h2>Heading</h2>"
        "<p>First paragraph</p>"
        "<p>Second paragraph</p>"
    )

    assert result == (
        "<!-- wp:heading -->\n"
        '<h2 class="wp-block-heading">Heading</h2>\n'
        "<!-- /wp:heading -->\n\n"
        "<!-- wp:paragraph -->\n"
        "<p>First paragraph</p>\n"
        "<!-- /wp:paragraph -->\n\n"
        "<!-- wp:paragraph -->\n"
        "<p>Second paragraph</p>\n"
        "<!-- /wp:paragraph -->"
    )


def test_render_hyperlink():
    result = render_document(
        '<p><a href="https://example.com">'
        'Website</a></p>'
    )

    assert (
        '<a href="https://example.com">Website</a>'
        in result
    )


def test_render_unicode():
    assert render_document(
        "<p>Čćžšđ &amp; tekst</p>"
    ) == (
        "<!-- wp:paragraph -->\n"
        "<p>Čćžšđ &amp; tekst</p>\n"
        "<!-- /wp:paragraph -->"
    )


def test_prevent_block_comment_injection():
    result = render_document(
        "<p>&lt;!-- /wp:paragraph --&gt;</p>"
    )

    assert result.count(
        "<!-- /wp:paragraph -->"
    ) == 1

    assert "&lt;!-- /wp:paragraph --&gt;" in result


def test_preserve_div_as_custom_html():
    assert render_document(
        "<div><p>Text</p></div>"
    ) == (
        "<!-- wp:html -->\n"
        "<div><p>Text</p></div>\n"
        "<!-- /wp:html -->"
    )


@pytest.mark.parametrize(
    ("tag", "opening"),
    [
        ("ul", "<!-- wp:list -->"),
        ("ol", '<!-- wp:list {"ordered":true} -->'),
    ],
)
def test_render_native_list(tag, opening):
    html = (
        f"<{tag}>"
        "<li>First</li>"
        "<li>Second</li>"
        f"</{tag}>"
    )

    assert render_document(html) == (
        f"{opening}\n"
        f'<{tag} class="wp-block-list">'
        "<!-- wp:list-item -->\n"
        "<li>First</li>\n"
        "<!-- /wp:list-item -->\n\n"
        "<!-- wp:list-item -->\n"
        "<li>Second</li>\n"
        "<!-- /wp:list-item -->"
        f"</{tag}>\n"
        "<!-- /wp:list -->"
    )


@pytest.mark.parametrize(
    "html",
    [
        "Unexpected text",
        "<span>Unexpected element</span>",
        "<li>Orphan item</li>",
    ],
)
def test_reject_invalid_wordpress_block(html):
    with pytest.raises(ValueError):
        render_document(html)

def test_render_nested_native_lists():
    result = render_document(
        "<ul>"
        "<li>Parent"
        "<ol><li>Child</li></ol>"
        "</li>"
        "<li>Second</li>"
        "</ul>"
    )

    assert result == (
        "<!-- wp:list -->\n"
        '<ul class="wp-block-list">'
        "<!-- wp:list-item -->\n"
        '<li>Parent<!-- wp:list {"ordered":true} -->\n'
        '<ol class="wp-block-list">'
        "<!-- wp:list-item -->\n"
        "<li>Child</li>\n"
        "<!-- /wp:list-item -->"
        "</ol>\n"
        "<!-- /wp:list --></li>\n"
        "<!-- /wp:list-item -->\n\n"
        "<!-- wp:list-item -->\n"
        "<li>Second</li>\n"
        "<!-- /wp:list-item -->"
        "</ul>\n"
        "<!-- /wp:list -->"
    )


def test_render_ordered_list_with_custom_start():
    result = render_document(
        '<ol start="5"><li>First</li></ol>'
    )

    assert result.startswith(
        '<!-- wp:list {"ordered":true,"start":5} -->'
    )

    assert '<ol class="wp-block-list" start="5">' in result


@pytest.mark.parametrize(
    "start",
    ["0", "-1", "invalid", "99999999999"],
)
def test_ignore_invalid_list_start(start):
    result = render_document(
        f'<ol start="{start}">'
        "<li>First</li></ol>"
    )

    assert result.startswith(
        '<!-- wp:list {"ordered":true} -->'
    )

    assert "start=" not in result


def test_preserve_list_item_formatting():
    result = render_document(
        "<ul>"
        "<li><strong>Bold</strong></li>"
        "<li><em>Italic</em></li>"
        "</ul>"
    )

    assert "<li><strong>Bold</strong></li>" in result
    assert "<li><em>Italic</em></li>" in result
    assert "<!-- wp:html -->" not in result


def test_preserve_inherited_list_formatting():
    result = render_document(
        '<ul style="font-weight:700;">'
        "<li>First</li>"
        "<li>Second</li>"
        "</ul>"
    )

    assert "<li><strong>First</strong></li>" in result
    assert "<li><strong>Second</strong></li>" in result


def test_preserve_link_inside_list_item():
    result = render_document(
        "<ul><li>"
        '<a href="https://example.com">Website</a>'
        "</li></ul>"
    )

    assert (
        '<li><a href="https://example.com">'
        'Website</a></li>'
    ) in result


def test_preserve_aligned_list_as_custom_html():
    result = render_document(
        '<ul align="center">'
        "<li>First</li>"
        "</ul>"
    )

    assert result == (
        "<!-- wp:html -->\n"
        '<ul style="text-align:center">'
        "<li>First</li></ul>\n"
        "<!-- /wp:html -->"
    )


def test_preserve_aligned_list_item_as_custom_html():
    result = render_document(
        '<ul><li align="right">First</li></ul>'
    )

    assert result == (
        "<!-- wp:html -->\n"
        '<ul><li style="text-align:right">'
        "First</li></ul>\n"
        "<!-- /wp:html -->"
    )


def test_preserve_complex_list_item_as_custom_html():
    result = render_document(
        "<ul><li>"
        "<p>First paragraph</p>"
        "<p>Second paragraph</p>"
        "</li></ul>"
    )

    assert result == (
        "<!-- wp:html -->\n"
        "<ul><li>"
        "<p>First paragraph</p>"
        "<p>Second paragraph</p>"
        "</li></ul>\n"
        "<!-- /wp:html -->"
    )


def test_preserve_text_after_nested_list():
    result = render_document(
        "<ul><li>"
        "Before"
        "<ol><li>Child</li></ol>"
        "After"
        "</li></ul>"
    )

    assert result == (
        "<!-- wp:html -->\n"
        "<ul><li>"
        "Before"
        "<ol><li>Child</li></ol>"
        "After"
        "</li></ul>\n"
        "<!-- /wp:html -->"
    )


@pytest.mark.parametrize(
    "html",
    [
        "<ul>Unexpected text</ul>",
        "<ul><p>Invalid item</p></ul>",
    ],
)
def test_reject_invalid_list_structure(html):
    with pytest.raises(ValueError):
        render_document(html)


@pytest.mark.usefixtures("qapp")
@pytest.mark.parametrize("tag", ["ul", "ol"])
def test_render_qt_generated_native_list(tag):
    qt_document = QTextDocument()

    qt_document.setHtml(
        f"<{tag}>"
        "<li>First</li>"
        "<li>Second</li>"
        f"</{tag}>"
    )

    document = RichTextDocument(
        plain_text=qt_document.toPlainText(),
        html=qt_document.toHtml(),
    )

    result = render_wordpress_rich_text(document)

    assert result.count("<!-- wp:list-item -->") == 2
    assert f'<{tag} class="wp-block-list"' in result

    assert "First" in result
    assert "Second" in result
    assert "<!-- wp:html -->" not in result