import pytest

from PySide6.QtGui import QColor, QTextCharFormat

from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.ui.settings_page import SettingsPage


def test_settings_page_starts_with_default_preferences(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    assert page.preferences() == (
        LanguageAppearancePreferences()
    )

    assert not page.save_button.isEnabled()

    assert not page.english_font_selector.isEnabled()
    assert not page.croatian_font_selector.isEnabled()

    assert page.preview.isReadOnly()


def test_settings_page_loads_saved_preferences(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    preferences = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.BOTH,
        english_font_family="Sans Serif",
        croatian_font_family="Serif",
    )

    page.set_preferences(preferences)

    assert page.preferences() == preferences

    assert page.english_font_selector.isEnabled()
    assert page.croatian_font_selector.isEnabled()

    assert not page.save_button.isEnabled()


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_settings_page_updates_preview(
    qtbot,
    mode: LanguageIdentificationMode,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            mode.value
        )
    )

    document = page.preview.document()

    english_format = (
        document.findBlockByNumber(0)
        .begin()
        .fragment()
        .charFormat()
    )

    croatian_format = (
        document.findBlockByNumber(1)
        .begin()
        .fragment()
        .charFormat()
    )

    assert page.english_font_selector.isEnabled() == (
        mode.shows_font
    )

    assert page.croatian_font_selector.isEnabled() == (
        mode.shows_font
    )

    if mode.shows_font:
        assert english_format.fontFamilies() == [
            "Sans Serif"
        ]

        assert croatian_format.fontFamilies() == [
            "Serif"
        ]

    if mode.shows_underline:
        assert english_format.underlineColor() == (
            QColor("#16a34a")
        )

        assert croatian_format.underlineColor() == (
            QColor("#2563eb")
        )

    else:
        assert english_format.underlineStyle() == (
            QTextCharFormat.UnderlineStyle.NoUnderline
        )

        assert croatian_format.underlineStyle() == (
            QTextCharFormat.UnderlineStyle.NoUnderline
        )


def test_changing_preferences_enables_save(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.FONT.value
        )
    )

    assert page.save_button.isEnabled()


def test_save_emits_current_preferences(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.BOTH.value
        )
    )

    with qtbot.waitSignal(
        page.save_requested,
        timeout=1000,
    ) as blocker:
        page.save_button.click()

    assert blocker.args == [
        page.preferences()
    ]


def test_loading_saved_preferences_disables_save(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    page.mode_selector.setCurrentIndex(
        page.mode_selector.findData(
            LanguageIdentificationMode.FONT.value
        )
    )

    assert page.save_button.isEnabled()

    page.set_preferences(
        page.preferences()
    )

    assert not page.save_button.isEnabled()


def test_restore_defaults_does_not_save_automatically(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    page.set_preferences(
        LanguageAppearancePreferences(
            mode=LanguageIdentificationMode.BOTH,
        )
    )

    requests = []

    page.save_requested.connect(
        requests.append
    )

    page.reset_button.click()

    assert page.preferences() == (
        LanguageAppearancePreferences()
    )

    assert page.save_button.isEnabled()
    assert requests == []


def test_unavailable_saved_font_is_preserved(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    preferences = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.FONT,
        english_font_family=(
            "SocialFlow Unavailable Test Font"
        ),
    )

    page.set_preferences(preferences)

    assert page.preferences() == preferences

    assert page.english_font_selector.currentText() == (
        "SocialFlow Unavailable Test Font (unavailable for text)"
    )

    english_format = (
        page.preview.document()
        .findBlockByNumber(0)
        .begin()
        .fragment()
        .charFormat()
    )

    assert english_format.fontFamilies() == [
        "Sans Serif"
    ]

    assert not page.save_button.isEnabled()

def test_preview_uses_larger_text_and_paragraph_spacing(
    qtbot,
) -> None:
    page = SettingsPage()
    qtbot.addWidget(page)

    document = page.preview.document()

    english_block = document.findBlockByNumber(0)
    croatian_block = document.findBlockByNumber(1)

    assert document.documentMargin() == 8.0

    assert (
        english_block.begin()
        .fragment()
        .charFormat()
        .fontPointSize()
        == 14.0
    )

    assert (
        croatian_block.begin()
        .fragment()
        .charFormat()
        .fontPointSize()
        == 14.0
    )

    assert english_block.blockFormat().bottomMargin() == 8.0