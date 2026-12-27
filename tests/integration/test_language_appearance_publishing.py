import pytest

from PySide6.QtGui import (
    QFont,
    QTextCharFormat,
    QTextCursor,
)

from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.modules.posts.services.rich_text_plain_renderer import (
    render_post_plain_text,
)
from socialflow.modules.posts.views.post_editor import PostEditor
from socialflow.modules.wordpress.mappers.wordpress_rich_text_renderer import (
    render_wordpress_rich_text,
)


MIXED_LANGUAGE_TEXT = (
    "Today we are publishing important news.\n"
    "Danas objavljujemo važnu vijest."
)


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_automatic_language_appearance_preserves_plain_post(
    qtbot,
    mode: LanguageIdentificationMode,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.set_language_appearance_preferences(
        LanguageAppearancePreferences(mode=mode)
    )

    editor.text_editor.setPlainText(
        MIXED_LANGUAGE_TEXT
    )

    post = editor.publish_request().post

    assert post.text == MIXED_LANGUAGE_TEXT
    assert post.rich_text is None

    assert render_post_plain_text(post) == (
        MIXED_LANGUAGE_TEXT
    )


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_language_appearance_preserves_manual_publishing_formatting(
    qtbot,
    mode: LanguageIdentificationMode,
) -> None:
    editor = PostEditor()
    qtbot.addWidget(editor)

    editor.text_editor.setPlainText(
        MIXED_LANGUAGE_TEXT
    )

    cursor = editor.text_editor.textCursor()

    cursor.setPosition(0)
    cursor.setPosition(
        5,
        QTextCursor.MoveMode.KeepAnchor,
    )

    manual_format = QTextCharFormat()

    manual_format.setFontFamilies(
        ["Courier New"]
    )

    manual_format.setFontWeight(
        QFont.Weight.Bold.value
    )

    cursor.mergeCharFormat(
        manual_format
    )

    original = editor.publish_request().post

    assert original.rich_text is not None

    original_wordpress = render_wordpress_rich_text(
        original.rich_text
    )

    editor.set_language_appearance_preferences(
        LanguageAppearancePreferences(
            mode=mode,
            english_font_family="Sans Serif",
            croatian_font_family="Serif",
        )
    )

    updated = editor.publish_request().post

    assert updated == original
    assert updated.rich_text is not None

    wordpress_content = render_wordpress_rich_text(
        updated.rich_text
    )

    assert wordpress_content == original_wordpress

    assert "font-family:" in wordpress_content
    assert "Courier New" in wordpress_content
    assert "<strong>" in wordpress_content

    assert "Sans Serif" not in wordpress_content
    assert "Serif" not in wordpress_content
    assert "-qt-user-state" not in wordpress_content

    assert render_post_plain_text(updated) == (
        MIXED_LANGUAGE_TEXT
    )


def test_restored_post_preserves_manual_font_under_language_appearance(
    qtbot,
) -> None:
    source = PostEditor()
    qtbot.addWidget(source)

    source.text_editor.setPlainText(
        MIXED_LANGUAGE_TEXT
    )

    cursor = source.text_editor.textCursor()

    cursor.setPosition(0)
    cursor.setPosition(
        5,
        QTextCursor.MoveMode.KeepAnchor,
    )

    manual_format = QTextCharFormat()

    manual_format.setFontFamilies(
        ["Courier New"]
    )

    cursor.mergeCharFormat(
        manual_format
    )

    stored_post = source.post()

    assert stored_post.rich_text is not None

    target = PostEditor()
    qtbot.addWidget(target)

    target.set_language_appearance_preferences(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.BOTH,
        )
    )

    target.load_post(stored_post)

    assert target.post_text() == (
        MIXED_LANGUAGE_TEXT
    )

    cursor = target.text_editor.textCursor()
    cursor.setPosition(1)

    assert cursor.charFormat().fontFamilies() == [
        "Courier New"
    ]

    restored_post = target.publish_request().post

    assert restored_post.rich_text is not None

    wordpress_content = render_wordpress_rich_text(
        restored_post.rich_text
    )

    assert "Courier New" in wordpress_content
    assert "Sans Serif" not in wordpress_content
    assert "Serif" not in wordpress_content

    assert render_post_plain_text(restored_post) == (
        MIXED_LANGUAGE_TEXT
    )