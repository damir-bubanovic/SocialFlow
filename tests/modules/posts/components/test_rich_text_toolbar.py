import pytest

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QTextCharFormat,
    QTextCursor,
    QTextListFormat,
)
from PySide6.QtWidgets import (
    QColorDialog,
    QInputDialog,
    QMessageBox,
    QTextEdit,
)

from socialflow.modules.posts.components.rich_text_toolbar import (
    RichTextToolbar,
)


@pytest.fixture
def editor_and_toolbar(qtbot):
    editor = QTextEdit()
    qtbot.addWidget(editor)

    toolbar = RichTextToolbar(editor)
    qtbot.addWidget(toolbar)

    return editor, toolbar


def select_text(editor, start, end):
    cursor = editor.textCursor()

    cursor.setPosition(start)
    cursor.setPosition(
        end,
        QTextCursor.MoveMode.KeepAnchor,
    )

    editor.setTextCursor(cursor)


def character_format(editor, position):
    cursor = QTextCursor(editor.document())
    cursor.setPosition(position)
    cursor.movePosition(
        QTextCursor.MoveOperation.NextCharacter,
        QTextCursor.MoveMode.KeepAnchor,
    )

    return cursor.charFormat()


def test_toolbar_starts_without_active_formatting(
    editor_and_toolbar,
):
    _, toolbar = editor_and_toolbar

    assert not toolbar.bold_action.isChecked()
    assert not toolbar.italic_action.isChecked()
    assert not toolbar.underline_action.isChecked()
    assert not toolbar.strikethrough_action.isChecked()
    assert not toolbar.undo_action.isEnabled()
    assert not toolbar.redo_action.isEnabled()


def test_toolbar_applies_bold_to_selected_text(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Alpha Beta")
    select_text(editor, 0, 5)

    toolbar.bold_action.trigger()

    assert (
        character_format(editor, 1).fontWeight()
        == QFont.Weight.Bold.value
    )
    assert (
        character_format(editor, 7).fontWeight()
        != QFont.Weight.Bold.value
    )
    assert editor.toPlainText() == "Alpha Beta"


@pytest.mark.parametrize(
    ("action_name", "format_property"),
    [
        ("italic_action", "fontItalic"),
        ("underline_action", "fontUnderline"),
        ("strikethrough_action", "fontStrikeOut"),
    ],
)
def test_toolbar_toggles_character_formatting(
    editor_and_toolbar,
    action_name,
    format_property,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Hello")
    select_text(editor, 0, 5)

    action = getattr(toolbar, action_name)

    action.trigger()

    text_format = character_format(editor, 1)
    assert getattr(text_format, format_property)()

    action.trigger()

    text_format = character_format(editor, 1)
    assert not getattr(text_format, format_property)()

    assert editor.toPlainText() == "Hello"


def test_toolbar_formats_newly_typed_text(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    toolbar.bold_action.trigger()
    editor.insertPlainText("Bold text")

    assert (
        character_format(editor, 1).fontWeight()
        == QFont.Weight.Bold.value
    )


def test_toolbar_tracks_cursor_format(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Alpha Beta")
    select_text(editor, 0, 5)

    toolbar.bold_action.trigger()

    cursor = editor.textCursor()
    cursor.setPosition(8)
    editor.setTextCursor(cursor)

    assert not toolbar.bold_action.isChecked()

    cursor.setPosition(2)
    editor.setTextCursor(cursor)

    assert toolbar.bold_action.isChecked()


def test_toolbar_supports_undo_and_redo(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Hello")
    select_text(editor, 0, 5)

    toolbar.bold_action.trigger()

    assert toolbar.undo_action.isEnabled()

    toolbar.undo_action.trigger()

    assert (
        character_format(editor, 1).fontWeight()
        != QFont.Weight.Bold.value
    )
    assert toolbar.redo_action.isEnabled()

    toolbar.redo_action.trigger()

    assert (
        character_format(editor, 1).fontWeight()
        == QFont.Weight.Bold.value
    )

def test_toolbar_applies_font_size(editor_and_toolbar):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Alpha Beta")
    select_text(editor, 0, 5)

    toolbar.font_size_selector.setValue(24.0)

    assert (
        character_format(editor, 1).fontPointSize()
        == 24.0
    )
    assert (
        character_format(editor, 7).fontPointSize()
        != 24.0
    )
    assert editor.toPlainText() == "Alpha Beta"


def test_toolbar_applies_font_family(editor_and_toolbar):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Hello")
    select_text(editor, 0, 5)

    current_family = (
        toolbar.font_family_selector.currentFont().family()
    )

    family = next(
        (
            name
            for name in QFontDatabase.families()
            if name != current_family
        ),
        None,
    )

    if family is None:
        pytest.skip("No alternative font installed.")

    toolbar.font_family_selector.setCurrentFont(
        QFont(family)
    )

    assert family in (
        character_format(editor, 1).fontFamilies()
    )
    assert editor.toPlainText() == "Hello"


@pytest.mark.parametrize(
    ("action_name", "alignment"),
    [
        ("align_left_action", Qt.AlignmentFlag.AlignLeft),
        ("align_center_action", Qt.AlignmentFlag.AlignHCenter),
        ("align_right_action", Qt.AlignmentFlag.AlignRight),
        ("align_justify_action", Qt.AlignmentFlag.AlignJustify),
    ],
)
def test_toolbar_applies_paragraph_alignment(
    editor_and_toolbar,
    action_name,
    alignment,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Hello")

    action = getattr(toolbar, action_name)
    action.trigger()

    assert editor.alignment() & alignment
    assert action.isChecked()
    assert editor.toPlainText() == "Hello"


def test_toolbar_aligns_selected_paragraphs(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("First\nSecond")
    select_text(editor, 0, len(editor.toPlainText()))

    toolbar.align_center_action.trigger()

    first = editor.document().firstBlock()
    second = first.next()

    assert (
        first.blockFormat().alignment()
        & Qt.AlignmentFlag.AlignHCenter
    )
    assert (
        second.blockFormat().alignment()
        & Qt.AlignmentFlag.AlignHCenter
    )

@pytest.mark.parametrize("level", range(1, 7))
def test_toolbar_applies_heading_levels(
    editor_and_toolbar,
    level,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Article heading")

    index = toolbar.paragraph_style_selector.findData(
        level
    )

    toolbar.paragraph_style_selector.activated.emit(
        index
    )

    assert (
        editor.document().firstBlock()
        .blockFormat().headingLevel()
        == level
    )
    assert f"<h{level}" in editor.document().toHtml()
    assert editor.toPlainText() == "Article heading"


def test_toolbar_restores_normal_paragraph(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Article heading")

    toolbar.paragraph_style_selector.activated.emit(1)

    assert (
        editor.document().firstBlock()
        .blockFormat().headingLevel()
        == 1
    )

    toolbar.paragraph_style_selector.activated.emit(0)

    assert (
        editor.document().firstBlock()
        .blockFormat().headingLevel()
        == 0
    )


def test_heading_affects_only_selected_paragraph(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Heading\nNormal paragraph")

    select_text(editor, 0, 7)

    toolbar.paragraph_style_selector.activated.emit(2)

    first = editor.document().firstBlock()
    second = first.next()

    assert first.blockFormat().headingLevel() == 2
    assert second.blockFormat().headingLevel() == 0


@pytest.mark.parametrize(
    ("action_name", "style", "html_tag"),
    [
        (
            "bulleted_list_action",
            QTextListFormat.Style.ListDisc,
            "<ul",
        ),
        (
            "numbered_list_action",
            QTextListFormat.Style.ListDecimal,
            "<ol",
        ),
    ],
)
def test_toolbar_creates_and_removes_lists(
    editor_and_toolbar,
    action_name,
    style,
    html_tag,
):
    editor, toolbar = editor_and_toolbar

    original = "First\nSecond"

    editor.setPlainText(original)
    select_text(editor, 0, len(original))

    action = getattr(toolbar, action_name)
    action.trigger()

    first = editor.document().firstBlock()
    second = first.next()

    assert first.textList() is not None
    assert second.textList() is not None

    assert first.textList().format().style() == style
    assert first.textList().count() == 2

    assert html_tag in editor.document().toHtml()
    assert action.isChecked()
    assert editor.toPlainText() == original

    action.trigger()

    assert first.textList() is None
    assert second.textList() is None
    assert not action.isChecked()
    assert editor.toPlainText() == original


def test_toolbar_switches_list_type(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("First\nSecond")
    select_text(editor, 0, len(editor.toPlainText()))

    toolbar.bulleted_list_action.trigger()
    toolbar.numbered_list_action.trigger()

    first = editor.document().firstBlock()

    assert first.textList() is not None
    assert (
        first.textList().format().style()
        == QTextListFormat.Style.ListDecimal
    )

    assert not toolbar.bulleted_list_action.isChecked()
    assert toolbar.numbered_list_action.isChecked()
    assert first.textList().count() == 2

@pytest.mark.parametrize(
    ("action_name", "brush_name"),
    [
        ("text_color_action", "foreground"),
        ("text_highlight_action", "background"),
    ],
)
def test_color_applies_to_selected_text(
    editor_and_toolbar,
    monkeypatch,
    action_name,
    brush_name,
):
    editor, toolbar = editor_and_toolbar
    editor.setPlainText("Hello world")

    select_text(editor, 0, 5)

    color = QColor("#336699")

    monkeypatch.setattr(
        QColorDialog,
        "getColor",
        lambda *_args, **_kwargs: color,
    )

    getattr(toolbar, action_name).trigger()

    selected_format = character_format(editor, 0)
    unselected_format = character_format(editor, 6)

    assert getattr(selected_format, brush_name)().color() == color
    assert getattr(unselected_format, brush_name)().color() != color
    assert editor.toPlainText() == "Hello world"


@pytest.mark.parametrize(
    "action_name",
    [
        "text_color_action",
        "text_highlight_action",
    ],
)
def test_cancel_color_dialog_preserves_document(
    editor_and_toolbar,
    monkeypatch,
    action_name,
):
    editor, toolbar = editor_and_toolbar
    editor.setPlainText("Hello world")

    select_text(editor, 0, 5)

    original_html = editor.document().toHtml()

    monkeypatch.setattr(
        QColorDialog,
        "getColor",
        lambda *_args, **_kwargs: QColor(),
    )

    getattr(toolbar, action_name).trigger()

    assert editor.document().toHtml() == original_html


@pytest.mark.parametrize(
    ("action_name", "brush_name"),
    [
        ("text_color_action", "foreground"),
        ("text_highlight_action", "background"),
    ],
)
def test_color_applies_to_new_text(
    editor_and_toolbar,
    monkeypatch,
    action_name,
    brush_name,
):
    editor, toolbar = editor_and_toolbar

    color = QColor("#cc3300")

    monkeypatch.setattr(
        QColorDialog,
        "getColor",
        lambda *_args, **_kwargs: color,
    )

    getattr(toolbar, action_name).trigger()

    editor.insertPlainText("Hello")

    text_format = character_format(editor, 0)

    assert getattr(text_format, brush_name)().color() == color
    assert editor.toPlainText() == "Hello"

def test_toolbar_creates_link_from_selection(
    editor_and_toolbar,
    monkeypatch,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Visit website")
    select_text(editor, 6, 13)

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        lambda *_args, **_kwargs: (
            "https://example.com",
            True,
        ),
    )

    toolbar.insert_link_action.trigger()

    linked_format = character_format(editor, 7)
    normal_format = character_format(editor, 1)

    assert linked_format.isAnchor()
    assert (
        linked_format.anchorHref()
        == "https://example.com"
    )
    assert linked_format.fontUnderline()
    assert not normal_format.isAnchor()
    assert editor.toPlainText() == "Visit website"


def test_toolbar_inserts_link_without_selection(
    editor_and_toolbar,
    monkeypatch,
):
    editor, toolbar = editor_and_toolbar

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        lambda *_args, **_kwargs: (
            "https://example.com",
            True,
        ),
    )

    toolbar.insert_link_action.trigger()

    assert editor.toPlainText() == "https://example.com"
    assert character_format(editor, 1).isAnchor()

    position = len(editor.toPlainText())

    editor.insertPlainText(" normal text")

    assert not character_format(
        editor,
        position + 1,
    ).isAnchor()


def test_toolbar_removes_selected_link(
    editor_and_toolbar,
    monkeypatch,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Visit website")
    select_text(editor, 6, 13)

    toolbar.bold_action.trigger()

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        lambda *_args, **_kwargs: (
            "https://example.com",
            True,
        ),
    )

    toolbar.insert_link_action.trigger()
    toolbar.remove_link_action.trigger()

    text_format = character_format(editor, 7)

    assert not text_format.isAnchor()
    assert not text_format.anchorHref()
    assert not text_format.fontUnderline()
    assert (
        text_format.fontWeight()
        == QFont.Weight.Bold.value
    )
    assert editor.toPlainText() == "Visit website"


@pytest.mark.parametrize(
    "address",
    [
        "",
        "example.com",
        "javascript:alert(1)",
        "file:///tmp/test.html",
        "ftp://example.com",
        "https://",
        "https://user:password@example.com",
    ],
)
def test_toolbar_rejects_invalid_links(
    editor_and_toolbar,
    monkeypatch,
    address,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Example")
    select_text(editor, 0, 7)

    original_html = editor.document().toHtml()
    warnings = []

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        lambda *_args, **_kwargs: (address, True),
    )

    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *_args, **_kwargs: warnings.append(True),
    )

    toolbar.insert_link_action.trigger()

    assert warnings == [True]
    assert editor.document().toHtml() == original_html


def test_toolbar_cancel_link_preserves_document(
    editor_and_toolbar,
    monkeypatch,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Example")
    select_text(editor, 0, 7)

    original_html = editor.document().toHtml()

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        lambda *_args, **_kwargs: ("", False),
    )

    toolbar.insert_link_action.trigger()

    assert editor.document().toHtml() == original_html

def test_toolbar_clears_selected_character_formatting(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Hello world")

    select_text(editor, 0, 11)

    text_format = QTextCharFormat()
    text_format.setFontWeight(QFont.Weight.Bold.value)
    text_format.setFontItalic(True)
    text_format.setFontUnderline(True)
    text_format.setFontStrikeOut(True)
    text_format.setFontPointSize(30.0)
    text_format.setForeground(QColor("#ff0000"))
    text_format.setBackground(QColor("#ffff00"))
    text_format.setAnchor(True)
    text_format.setAnchorHref("https://example.com")

    editor.mergeCurrentCharFormat(text_format)

    select_text(editor, 0, 5)

    toolbar.clear_formatting_action.trigger()

    cleared = character_format(editor, 1)
    unchanged = character_format(editor, 7)

    assert cleared.fontWeight() != QFont.Weight.Bold.value
    assert not cleared.fontItalic()
    assert not cleared.fontUnderline()
    assert not cleared.fontStrikeOut()
    assert cleared.fontPointSize() != 30.0
    assert cleared.foreground().style() == Qt.BrushStyle.NoBrush
    assert cleared.background().style() == Qt.BrushStyle.NoBrush
    assert not cleared.isAnchor()
    assert not cleared.anchorHref()

    assert unchanged.fontWeight() == QFont.Weight.Bold.value
    assert unchanged.fontItalic()
    assert unchanged.isAnchor()

    assert editor.toPlainText() == "Hello world"


def test_clear_formatting_preserves_heading(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Article heading")

    toolbar.paragraph_style_selector.activated.emit(2)

    original_size = character_format(
        editor, 1
    ).fontPointSize()

    select_text(editor, 0, len(editor.toPlainText()))

    toolbar.italic_action.trigger()
    toolbar.font_size_selector.setValue(48.0)

    toolbar.clear_formatting_action.trigger()

    text_format = character_format(editor, 1)

    block = editor.document().firstBlock()

    assert block.blockFormat().headingLevel() == 2
    assert text_format.fontWeight() == QFont.Weight.Bold.value
    assert text_format.fontPointSize() == original_size
    assert not text_format.fontItalic()
    assert editor.toPlainText() == "Article heading"


def test_clear_formatting_preserves_list_and_alignment(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    original = "First\nSecond"

    editor.setPlainText(original)
    select_text(editor, 0, len(original))

    toolbar.bulleted_list_action.trigger()
    toolbar.align_center_action.trigger()
    toolbar.bold_action.trigger()

    toolbar.clear_formatting_action.trigger()

    first = editor.document().firstBlock()
    second = first.next()

    assert first.textList() is not None
    assert second.textList() is not None
    assert first.textList().count() == 2

    assert (
        first.textList().format().style()
        == QTextListFormat.Style.ListDisc
    )

    assert (
        first.blockFormat().alignment()
        & Qt.AlignmentFlag.AlignHCenter
    )

    assert (
        second.blockFormat().alignment()
        & Qt.AlignmentFlag.AlignHCenter
    )

    assert (
        character_format(editor, 1).fontWeight()
        != QFont.Weight.Bold.value
    )

    assert editor.toPlainText() == original


def test_clear_formatting_resets_new_text_format(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    toolbar.bold_action.trigger()
    editor.insertPlainText("Bold")

    toolbar.clear_formatting_action.trigger()
    editor.insertPlainText(" normal")

    assert (
        character_format(editor, 1).fontWeight()
        == QFont.Weight.Bold.value
    )

    assert (
        character_format(editor, 6).fontWeight()
        != QFont.Weight.Bold.value
    )

    assert editor.toPlainText() == "Bold normal"


def test_clear_formatting_supports_undo(
    editor_and_toolbar,
):
    editor, toolbar = editor_and_toolbar

    editor.setPlainText("Example")
    select_text(editor, 0, 7)

    toolbar.bold_action.trigger()
    toolbar.clear_formatting_action.trigger()

    assert (
        character_format(editor, 1).fontWeight()
        != QFont.Weight.Bold.value
    )

    toolbar.undo_action.trigger()

    assert (
        character_format(editor, 1).fontWeight()
        == QFont.Weight.Bold.value
    )