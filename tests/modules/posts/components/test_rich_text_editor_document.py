import pytest

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QTextCharFormat,
    QTextCursor,
    QTextListFormat,
)
from PySide6.QtWidgets import QTextEdit

from socialflow.modules.posts.components.rich_text_editor_document import (
    capture_rich_text_document,
    restore_editor_document,
)
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.services.rich_text_html_parser import (
    validate_rich_text_plain_text,
)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "Hello from SocialFlow",
        "Čćžšđ",
        "First paragraph\nSecond paragraph",
    ],
)
def test_plain_text_does_not_create_rich_text_document(
    qtbot,
    text,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText(text)

    assert capture_rich_text_document(
        editor.document()
    ) is None


@pytest.mark.parametrize(
    "formatting",
    [
        "bold",
        "italic",
        "underline",
        "strikethrough",
        "font_family",
        "font_size",
        "foreground",
        "background",
        "link",
    ],
)
def test_captures_character_formatting(
    qtbot,
    formatting,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("SocialFlow Čćžšđ")

    cursor = editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)

    text_format = QTextCharFormat()

    if formatting == "bold":
        text_format.setFontWeight(
            QFont.Weight.Bold.value
        )

    elif formatting == "italic":
        text_format.setFontItalic(True)

    elif formatting == "underline":
        text_format.setFontUnderline(True)

    elif formatting == "strikethrough":
        text_format.setFontStrikeOut(True)

    elif formatting == "font_family":
        text_format.setFontFamilies(["Serif"])

    elif formatting == "font_size":
        text_format.setFontPointSize(24.0)

    elif formatting == "foreground":
        text_format.setForeground(QColor("#336699"))

    elif formatting == "background":
        text_format.setBackground(QColor("#ffff00"))

    elif formatting == "link":
        text_format.setAnchor(True)
        text_format.setAnchorHref(
            "https://example.com"
        )

    cursor.mergeCharFormat(text_format)

    result = capture_rich_text_document(
        editor.document()
    )

    assert result is not None
    assert result.plain_text == "SocialFlow Čćžšđ"
    assert result.html == editor.document().toHtml()
    assert result.format_version == 1

    validate_rich_text_plain_text(result)


@pytest.mark.parametrize(
    "alignment",
    [
        Qt.AlignmentFlag.AlignHCenter,
        Qt.AlignmentFlag.AlignRight,
        Qt.AlignmentFlag.AlignJustify,
    ],
)
def test_captures_paragraph_alignment(
    qtbot,
    alignment,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("Aligned paragraph")
    editor.setAlignment(alignment)

    result = capture_rich_text_document(
        editor.document()
    )

    assert result is not None
    assert result.plain_text == "Aligned paragraph"

    validate_rich_text_plain_text(result)


def test_captures_heading(qtbot) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("SocialFlow heading")

    cursor = editor.textCursor()
    block_format = cursor.blockFormat()
    block_format.setHeadingLevel(2)
    cursor.setBlockFormat(block_format)

    result = capture_rich_text_document(
        editor.document()
    )

    assert result is not None
    assert result.plain_text == "SocialFlow heading"

    validate_rich_text_plain_text(result)


@pytest.mark.parametrize(
    "style",
    [
        QTextListFormat.Style.ListDisc,
        QTextListFormat.Style.ListDecimal,
    ],
)
def test_captures_list_formatting(
    qtbot,
    style,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("First item\nSecond item")

    cursor = editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    cursor.createList(style)

    result = capture_rich_text_document(
        editor.document()
    )

    assert result is not None
    assert result.plain_text == editor.toPlainText()

    validate_rich_text_plain_text(result)

@pytest.mark.parametrize(
    "text",
    [
        "Formatted SocialFlow post",
        "Čćžšđ",
        "First paragraph\nSecond paragraph",
        "First paragraph\n\nSecond paragraph",
        "Multiple  spaces",
    ],
)
def test_restores_formatted_document(
    qtbot,
    text,
) -> None:
    source = QTextEdit()
    qtbot.addWidget(source)

    source.setPlainText(text)

    cursor = source.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)

    text_format = QTextCharFormat()
    text_format.setFontWeight(QFont.Weight.Bold.value)
    text_format.setFontItalic(True)
    text_format.setFontPointSize(24.0)

    cursor.mergeCharFormat(text_format)

    rich_text = capture_rich_text_document(
        source.document()
    )

    assert rich_text is not None

    target = QTextEdit()
    qtbot.addWidget(target)

    restore_editor_document(
        target,
        text,
        rich_text,
    )

    assert target.toPlainText() == text

    cursor = target.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.Start)
    cursor.movePosition(QTextCursor.MoveOperation.NextCharacter)

    restored_format = cursor.charFormat()

    assert restored_format.fontWeight() == QFont.Weight.Bold.value
    assert restored_format.fontItalic()
    assert restored_format.fontPointSize() == 24.0

    assert capture_rich_text_document(
        target.document()
    ) is not None


def test_restoring_plain_text_removes_previous_formatting(
    qtbot,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setHtml("<p><strong>Old post</strong></p>")

    restore_editor_document(
        editor,
        "New plain-text post",
        None,
    )

    assert editor.toPlainText() == "New plain-text post"

    assert capture_rich_text_document(
        editor.document()
    ) is None


@pytest.mark.parametrize(
    "html",
    [
        "<html><body><p>Different text</p></body></html>",
        "<html><body><script>Stored post</script></body></html>",
        '<html><body><img src="example.png" /></body></html>',
        "<html><body><p>Stored post</body></html>",
    ],
)
def test_invalid_document_preserves_current_content(
    qtbot,
    html,
) -> None:
    editor = QTextEdit()
    qtbot.addWidget(editor)

    editor.setPlainText("Current draft")

    document = RichTextDocument(
        plain_text="Stored post",
        html=html,
    )

    with pytest.raises(ValueError):
        restore_editor_document(
            editor,
            document.plain_text,
            document,
        )

    assert editor.toPlainText() == "Current draft"