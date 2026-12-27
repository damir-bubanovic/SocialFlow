import pytest

from socialflow.modules.posts.services.rich_text_formatting import (
    RichTextFormatting,
    parse_rich_text_formatting,
    validate_rich_text_link,
)


def test_empty_formatting():
    assert (
        parse_rich_text_formatting("")
        == RichTextFormatting()
    )


def test_parse_complete_formatting():
    formatting = parse_rich_text_formatting(
        "font-family:'Noto Sans','Arial';"
        "font-size:24pt;"
        "font-weight:700;"
        "font-style:italic;"
        "text-decoration:underline line-through;"
        "color:#336699;"
        "background-color:#ffff00;"
        "text-align:center;"
    )

    assert formatting == RichTextFormatting(
        font_families=("Noto Sans", "Arial"),
        font_size="24pt",
        font_weight=700,
        italic=True,
        underline=True,
        strikethrough=True,
        text_color="#336699",
        background_color="#ffff00",
        alignment="center",
    )


def test_parse_explicit_normal_formatting():
    formatting = parse_rich_text_formatting(
        "font-weight:normal;"
        "font-style:normal;"
        "text-decoration:none;"
    )

    assert formatting.font_weight == 400
    assert formatting.italic is False
    assert formatting.underline is False
    assert formatting.strikethrough is False


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Arial", ("Arial",)),
        ("'DejaVu Sans'", ("DejaVu Sans",)),
        ('"Noto Sans"', ("Noto Sans",)),
        ("Arial,sans-serif", ("Arial", "sans-serif")),
        ("'České písmo'", ("České písmo",)),
        ("", None),
        ("'Unclosed", None),
        ("url(example.com)", None),
        ("<script>", None),
        ("Arial,,serif", None),
    ],
)
def test_font_family_validation(value, expected):
    formatting = parse_rich_text_formatting(
        f"font-family:{value};"
    )

    assert formatting.font_families == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12pt", "12pt"),
        ("24.5pt", "24.5pt"),
        ("16px", "16px"),
        ("12PT", "12pt"),
        ("192pt", "192pt"),
        ("256px", "256px"),
        ("0pt", None),
        ("-12pt", None),
        ("193pt", None),
        ("257px", None),
        ("1000pt", None),
        ("12em", None),
        ("50%", None),
        ("calc(10px)", None),
        ("NaNpt", None),
    ],
)
def test_font_size_validation(value, expected):
    formatting = parse_rich_text_formatting(
        f"font-size:{value};"
    )

    assert formatting.font_size == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("normal", 400),
        ("bold", 700),
        ("400", 400),
        ("700", 700),
        ("900", 900),
        ("0", None),
        ("1000", None),
        ("invalid", None),
    ],
)
def test_font_weight_validation(value, expected):
    formatting = parse_rich_text_formatting(
        f"font-weight:{value};"
    )

    assert formatting.font_weight == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("#FFFFFF", "#ffffff"),
        ("#abc", "#aabbcc"),
        ("#000000", "#000000"),
        ("#123456", "#123456"),
        ("#12345", None),
        ("#xyz", None),
        ("url(example.com)", None),
        ("expression(alert(1))", None),
        ("invalid", None),
    ],
)
def test_color_validation(value, expected):
    formatting = parse_rich_text_formatting(
        f"color:{value};"
        f"background-color:{value};"
    )

    assert formatting.text_color == expected
    assert formatting.background_color == expected


@pytest.mark.parametrize(
    "alignment",
    ["left", "center", "right", "justify"],
)
def test_supported_alignment(alignment):
    formatting = parse_rich_text_formatting(
        f"text-align:{alignment};"
    )

    assert formatting.alignment == alignment


def test_alignment_from_html_attribute():
    formatting = parse_rich_text_formatting(
        "",
        align="center",
    )

    assert formatting.alignment == "center"


def test_css_alignment_overrides_html_attribute():
    formatting = parse_rich_text_formatting(
        "text-align:right;",
        align="center",
    )

    assert formatting.alignment == "right"


def test_unsupported_properties_are_ignored():
    formatting = parse_rich_text_formatting(
        "position:absolute;"
        "background-image:url(example.com);"
        "margin-top:100px;"
        "-qt-block-indent:1;"
        "-qt-paragraph-type:empty;"
        "text-indent:0px;"
    )

    assert formatting == RichTextFormatting()


def test_preserves_valid_formatting_with_unknown_properties():
    formatting = parse_rich_text_formatting(
        "-qt-block-indent:0;"
        "font-weight:700;"
        "margin-bottom:12px;"
        "color:#336699;"
    )

    assert formatting.font_weight == 700
    assert formatting.text_color == "#336699"


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com",
        "http://example.com",
        "https://example.com/article",
        "https://example.com/?a=1&b=2",
        "https://example.com/#heading",
        "https://example.com:8443/article",
        "https://example.com/%C4%8Dlanak",
        "https://[::1]:8080/",
    ],
)
def test_accepts_valid_links(url):
    assert validate_rich_text_link(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "",
        "example.com",
        "//example.com",
        "javascript:alert(1)",
        "data:text/html,test",
        "file:///tmp/test.html",
        "ftp://example.com",
        "https://",
        "https://user:password@example.com",
        "https://@example.com",
        "https://example.com:99999",
        "https://example.com:0",
        "https://example.com:invalid",
        "https://example.com/with space",
        "https://example.com/\ntext",
        "https://example.com/\\text",
        'https://example.com/"text',
        "https://example.com/<text>",
        "https://example.com/%ZZ",
        "https://[invalid]",
    ],
)
def test_rejects_invalid_links(url):
    assert validate_rich_text_link(url) is None