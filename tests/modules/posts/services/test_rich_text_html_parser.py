import pytest

from PySide6.QtGui import QTextDocument

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    RichTextHtmlNode,
    parse_rich_text_html,
    validate_rich_text_plain_text,
)


def make_document(html: str) -> RichTextDocument:
    return RichTextDocument(
        plain_text="Example",
        html=html,
    )


def test_parser_extracts_document_body():
    document = make_document(
        "<html>"
        "<head>"
        "<title>Ignored title</title>"
        "<style>p { color: red; }</style>"
        "</head>"
        "<body><p>Hello</p></body>"
        "</html>"
    )

    root = parse_rich_text_html(document)

    assert root.tag == "body"
    assert len(root.children) == 1

    paragraph = root.children[0]

    assert isinstance(paragraph, RichTextHtmlNode)
    assert paragraph.tag == "p"
    assert paragraph.children == ["Hello"]


def test_parser_preserves_nested_formatting():
    document = make_document(
        '<body><p>'
        '<span style="font-weight:700;">'
        '<em>Hello</em>'
        '</span>'
        '</p></body>'
    )

    root = parse_rich_text_html(document)

    paragraph = root.children[0]

    assert isinstance(paragraph, RichTextHtmlNode)

    span = paragraph.children[0]

    assert isinstance(span, RichTextHtmlNode)
    assert span.tag == "span"
    assert span.attributes == {
        "style": "font-weight:700;",
    }

    italic = span.children[0]

    assert isinstance(italic, RichTextHtmlNode)
    assert italic.tag == "em"
    assert italic.children == ["Hello"]


def test_parser_preserves_unicode_and_entities():
    document = make_document(
        "<body><p>Čćžšđ &amp; &lt;tekst&gt;</p></body>"
    )

    root = parse_rich_text_html(document)

    paragraph = root.children[0]

    assert isinstance(paragraph, RichTextHtmlNode)
    assert paragraph.children == [
        "Čćžšđ & <tekst>",
    ]


def test_parser_preserves_line_breaks():
    document = make_document(
        "<body><p>First<br />Second</p></body>"
    )

    root = parse_rich_text_html(document)

    paragraph = root.children[0]

    assert isinstance(paragraph, RichTextHtmlNode)
    assert paragraph.children[0] == "First"

    line_break = paragraph.children[1]

    assert isinstance(line_break, RichTextHtmlNode)
    assert line_break.tag == "br"
    assert paragraph.children[2] == "Second"


@pytest.mark.parametrize(
    "tag",
    ["ul", "ol"],
)
def test_parser_preserves_lists(tag):
    document = make_document(
        f"<body><{tag}>"
        "<li>First</li>"
        "<li>Second</li>"
        f"</{tag}></body>"
    )

    root = parse_rich_text_html(document)

    text_list = root.children[0]

    assert isinstance(text_list, RichTextHtmlNode)
    assert text_list.tag == tag
    assert len(text_list.children) == 2

    first, second = text_list.children

    assert isinstance(first, RichTextHtmlNode)
    assert isinstance(second, RichTextHtmlNode)
    assert first.tag == "li"
    assert second.tag == "li"
    assert first.children == ["First"]
    assert second.children == ["Second"]


@pytest.mark.parametrize("level", range(1, 7))
def test_parser_preserves_headings(level):
    document = make_document(
        f"<body><h{level}>Heading</h{level}></body>"
    )

    root = parse_rich_text_html(document)

    heading = root.children[0]

    assert isinstance(heading, RichTextHtmlNode)
    assert heading.tag == f"h{level}"
    assert heading.children == ["Heading"]


def test_parser_discards_unsupported_attributes():
    document = make_document(
        '<body>'
        '<a href="https://example.com" '
        'onclick="alert(1)" id="external">'
        'Example'
        '</a>'
        '</body>'
    )

    root = parse_rich_text_html(document)

    link = root.children[0]

    assert isinstance(link, RichTextHtmlNode)
    assert link.attributes == {
        "href": "https://example.com",
    }


@pytest.mark.parametrize(
    "html",
    [
        "<p>No body</p>",
        "<body><p>Unclosed paragraph</body>",
        "<body><p>Unclosed body</p>",
        "<body><p>Wrong closing tag</div></body>",
        "<body></body><body></body>",
        "<body><script>alert(1)</script></body>",
        "<body><iframe></iframe></body>",
        '<body><img src="external.png" /></body>',
    ],
)
def test_parser_rejects_unsupported_or_malformed_html(html):
    with pytest.raises(ValueError):
        parse_rich_text_html(make_document(html))


def test_parser_rejects_excessive_nesting():
    html = (
        "<body>"
        + "<span>" * 100
        + "Example"
        + "</span>" * 100
        + "</body>"
    )

    with pytest.raises(ValueError, match="nesting"):
        parse_rich_text_html(make_document(html))


@pytest.mark.usefixtures("qapp")
def test_parser_accepts_qt_generated_document():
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

    root = parse_rich_text_html(document)

    tags = [
        child.tag
        for child in root.children
        if isinstance(child, RichTextHtmlNode)
    ]

    assert tags == ["h2", "p", "ul"]

@pytest.mark.parametrize(
    ("html", "plain_text"),
    [
        (
            "<body><p>Hello world</p></body>",
            "Hello world",
        ),
        (
            "<body><p>Hello <b>world</b></p></body>",
            "Hello world",
        ),
        (
            "<body><p>First</p><p>Second</p></body>",
            "First\nSecond",
        ),
        (
            "<body><p>First<br />Second</p></body>",
            "First\nSecond",
        ),
        (
            "<body><ul><li>First</li>"
            "<li>Second</li></ul></body>",
            "First\nSecond",
        ),
        (
            "<body><p>Čćžšđ &amp; tekst</p></body>",
            "Čćžšđ & tekst",
        ),
        (
            "<body><p>First&nbsp;&nbsp;Second</p></body>",
            "First  Second",
        ),
    ],
)
def test_validate_matching_plain_text(html, plain_text):
    document = RichTextDocument(
        plain_text=plain_text,
        html=html,
    )

    validate_rich_text_plain_text(document)


@pytest.mark.parametrize(
    ("html", "plain_text"),
    [
        (
            "<body><p>Different text</p></body>",
            "Original text",
        ),
        (
            "<body><p></p></body>",
            "Original text",
        ),
        (
            "<body></body>",
            "Original text",
        ),
        (
            "<body><p>HelloWorld</p></body>",
            "Hello World",
        ),
        (
            "<body><p>Original text</p>"
            "<p>Unexpected text</p></body>",
            "Original text",
        ),
    ],
)
def test_reject_mismatched_plain_text(html, plain_text):
    document = RichTextDocument(
        plain_text=plain_text,
        html=html,
    )

    with pytest.raises(
        ValueError,
        match="does not match",
    ):
        validate_rich_text_plain_text(document)


@pytest.mark.usefixtures("qapp")
def test_validate_qt_generated_plain_text():
    qt_document = QTextDocument()

    qt_document.setHtml(
        "<h2>Heading</h2>"
        "<p>Hello <strong>world</strong></p>"
        "<p>Čćžšđ<br />Second line</p>"
        "<ul><li>First</li><li>Second</li></ul>"
    )

    document = RichTextDocument(
        plain_text=qt_document.toPlainText(),
        html=qt_document.toHtml(),
    )

    validate_rich_text_plain_text(document)