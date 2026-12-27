import pytest

from PySide6.QtGui import (
    QColor,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import QTextEdit

from socialflow.modules.posts.services.language_detector import LanguageDetector
from socialflow.modules.posts.components.paragraph_language_highlighter import (
    ParagraphLanguageHighlighter,
)
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.modules.posts.components.rich_text_editor_document import (
    capture_rich_text_document,
)


def test_highlighter_preserves_document_text() -> None:
    document = QTextDocument()
    document.setPlainText(
        "Today we are publishing important news.\n"
        "Danas objavljujemo novu vijest."
    )

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )
    highlighter.rehighlight()

    assert document.toPlainText() == (
        "Today we are publishing important news.\n"
        "Danas objavljujemo novu vijest."
    )


def test_highlighter_assigns_language_to_each_block() -> None:
    document = QTextDocument()
    document.setPlainText(
        "Today we are publishing important news.\n"
        "Danas objavljujemo novu vijest.\n"
        "SocialFlow"
    )

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )
    highlighter.rehighlight()

    assert document.findBlockByNumber(0).userState() == 1
    assert document.findBlockByNumber(1).userState() == 2
    assert document.findBlockByNumber(2).userState() == 0

@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_highlighter_applies_selected_identification_mode(
    qtbot,
    mode: LanguageIdentificationMode,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText(
        "Today we are publishing important news.\n"
        "Danas objavljujemo novu vijest."
    )

    document = editor.document()

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )

    highlighter.rehighlight()

    original_html = document.toHtml()

    highlighter.set_preferences(
        LanguageAppearancePreferences(mode=mode)
    )

    highlighter.rehighlight()

    english_layout = (
        document.findBlockByNumber(0).layout()
    )

    croatian_layout = (
        document.findBlockByNumber(1).layout()
    )

    assert english_layout is not None
    assert croatian_layout is not None

    english_ranges = english_layout.formats()
    croatian_ranges = croatian_layout.formats()

    english_format = QTextCharFormat(
        english_ranges[0].format
    )

    croatian_format = QTextCharFormat(
        croatian_ranges[0].format
    )

    if mode.shows_font:
        assert english_format.fontFamilies() == [
            "Sans Serif"
        ]

        assert croatian_format.fontFamilies() == [
            "Serif"
        ]

    else:
        assert not english_format.fontFamilies()
        assert not croatian_format.fontFamilies()

    if mode.shows_underline:
        assert english_format.underlineColor() == (
            QColor("#16a34a")
        )

        assert croatian_format.underlineColor() == (
            QColor("#2563eb")
        )

    else:
        assert not english_format.fontUnderline()
        assert not croatian_format.fontUnderline()

    assert document.toHtml() == original_html

    assert capture_rich_text_document(document) is None


def test_manual_font_takes_priority_over_language_font(
    qtbot,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText(
        "Today we are publishing important news."
    )

    document = editor.document()

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )

    highlighter.set_preferences(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.FONT,
        )
    )

    cursor = QTextCursor(document)

    cursor.setPosition(0)
    cursor.setPosition(
        5,
        QTextCursor.MoveMode.KeepAnchor,
    )

    manual_format = QTextCharFormat()
    manual_format.setFontFamilies(["Monospace"])

    cursor.mergeCharFormat(manual_format)

    layout = document.begin().layout()

    assert layout is not None

    for format_range in layout.formats():
        if format_range.start < 5:
            assert not (
                format_range.format.fontFamilies()
            )

    assert any(
        format_range.start >= 5
        and format_range.format.fontFamilies() == [
            "Sans Serif"
        ]
        for format_range in layout.formats()
    )

    cursor.setPosition(1)

    assert cursor.charFormat().fontFamilies() == [
        "Monospace"
    ]

    assert capture_rich_text_document(
        document
    ) is not None


def test_unknown_language_has_no_automatic_formatting(
    qtbot,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("SocialFlow")

    document = editor.document()

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )

    highlighter.set_preferences(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.BOTH,
        )
    )

    layout = document.begin().layout()

    assert layout is not None
    assert not layout.formats()

    assert document.begin().userState() == (
        ParagraphLanguageHighlighter.UNKNOWN
    )


def test_unavailable_language_font_uses_fallback(
    qtbot,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText(
        "Danas objavljujemo novu vijest."
    )

    document = editor.document()

    highlighter = ParagraphLanguageHighlighter(
        document,
        LanguageDetector(),
    )

    highlighter.set_preferences(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.FONT,
            croatian_font_family=(
                "SocialFlow Unavailable Test Font"
            ),
        )
    )

    layout = document.begin().layout()

    assert layout is not None

    assert layout.formats()[0].format.fontFamilies() == [
        "Serif"
    ]