import re
from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QFont,
    QTextCharFormat,
    QTextDocument,
)

from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from PySide6.QtWidgets import QTextEdit

from socialflow.modules.posts.services.rich_text_html_parser import (
    validate_rich_text_plain_text,
)
from socialflow.modules.posts.services.rich_text_html_renderer import (
    render_rich_text_html,
)


def _has_character_formatting(
    text_format: QTextCharFormat,
) -> bool:
    """Return whether a character format contains rich-text styling."""
    return bool(
        text_format.fontWeight() != QFont.Weight.Normal.value
        or text_format.fontItalic()
        or text_format.fontUnderline()
        or text_format.fontStrikeOut()
        or text_format.fontFamilies()
        or text_format.fontPointSize() > 0
        or text_format.isAnchor()
        or text_format.foreground().style()
        != Qt.BrushStyle.NoBrush
        or text_format.background().style()
        != Qt.BrushStyle.NoBrush
    )


def _has_document_formatting(
    document: QTextDocument,
) -> bool:
    """Check persistent formatting independently of syntax highlighting."""
    block = document.begin()

    while block.isValid():
        block_format = block.blockFormat()

        if block_format.headingLevel() > 0:
            return True

        if block.textList() is not None:
            return True

        if block_format.alignment() & (
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignJustify
        ):
            return True

        iterator = block.begin()

        while not iterator.atEnd():
            fragment = iterator.fragment()

            if (
                fragment.isValid()
                and _has_character_formatting(
                    fragment.charFormat()
                )
            ):
                return True

            iterator += 1

        block = block.next()

    return False


def capture_rich_text_document(
    document: QTextDocument,
) -> RichTextDocument | None:
    """Capture formatted editor content for storage and publishing."""
    plain_text = document.toPlainText()

    if not plain_text.strip():
        return None

    if not _has_document_formatting(document):
        return None

    return RichTextDocument(
        plain_text=plain_text,
        html=document.toHtml(),
    )

def _prepare_editor_html(
    document: RichTextDocument,
) -> str:
    """Prepare validated rich-text HTML for Qt restoration."""
    validate_rich_text_plain_text(document)

    fragment = render_rich_text_html(document)

    # Preserve Qt's representation of empty paragraphs.
    fragment = re.sub(
        r'<(p|li|h[1-6])(?: style="([^"]*)")?><br /></\1>',
        lambda match: (
            f'<{match[1]} style="-qt-paragraph-type:empty;'
            f'{match[2] or ""}"><br /></{match[1]}>'
        ),
        fragment,
    )

    return (
        "<html>"
        "<head>"
        "<style>"
        "p, li, h1, h2, h3, h4, h5, h6 "
        "{ white-space: pre-wrap; }"
        "</style>"
        "</head>"
        f"<body>{fragment}</body>"
        "</html>"
    )


def restore_editor_document(
    editor: QTextEdit,
    plain_text: str,
    rich_text: RichTextDocument | None,
) -> None:
    """Restore plain or formatted content into the editor."""
    if rich_text is None:
        editor.clear()
        editor.setCurrentCharFormat(QTextCharFormat())
        editor.setPlainText(plain_text)
        return

    if rich_text.plain_text != plain_text:
        raise ValueError(
            "Rich-text document does not match post text."
        )

    html = _prepare_editor_html(rich_text)

    preview = QTextDocument()
    preview.setDefaultFont(
        editor.document().defaultFont()
    )
    preview.setHtml(html)

    if preview.toPlainText() != plain_text:
        raise ValueError(
            "Rich-text document could not be restored "
            "without changing its text."
        )

    editor.setHtml(html)