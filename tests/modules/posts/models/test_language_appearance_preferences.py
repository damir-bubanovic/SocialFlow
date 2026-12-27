from typing import Any, cast

import pytest

from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)


def test_default_language_appearance_preferences() -> None:
    preferences = LanguageAppearancePreferences()

    assert preferences.mode is (
        LanguageIdentificationMode.UNDERLINE
    )

    assert preferences.english_font_family == "Sans Serif"
    assert preferences.croatian_font_family == "Serif"

    assert preferences.mode.shows_underline
    assert not preferences.mode.shows_font


@pytest.mark.parametrize(
    ("mode", "shows_underline", "shows_font"),
    [
        (
            LanguageIdentificationMode.UNDERLINE,
            True,
            False,
        ),
        (
            LanguageIdentificationMode.FONT,
            False,
            True,
        ),
        (
            LanguageIdentificationMode.BOTH,
            True,
            True,
        ),
    ],
)
def test_language_identification_mode(
    mode,
    shows_underline,
    shows_font,
) -> None:
    assert mode.shows_underline is shows_underline
    assert mode.shows_font is shows_font


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_returns_configured_language_fonts(mode) -> None:
    preferences = LanguageAppearancePreferences(
        mode=mode,
        english_font_family="Arial",
        croatian_font_family="Georgia",
    )

    assert preferences.font_family_for(
        Language.ENGLISH
    ) == "Arial"

    assert preferences.font_family_for(
        Language.CROATIAN
    ) == "Georgia"


@pytest.mark.parametrize(
    "language",
    [
        Language.ENGLISH,
        Language.CROATIAN,
        None,
    ],
)
def test_underline_mode_does_not_override_fonts(
    language,
) -> None:
    preferences = LanguageAppearancePreferences(
        mode=LanguageIdentificationMode.UNDERLINE,
    )

    assert preferences.font_family_for(language) is None


@pytest.mark.parametrize(
    "mode",
    [
        LanguageIdentificationMode.UNDERLINE,
        LanguageIdentificationMode.FONT,
        LanguageIdentificationMode.BOTH,
    ],
)
def test_unknown_language_uses_default_editor_font(
    mode: LanguageIdentificationMode,
) -> None:
    preferences = LanguageAppearancePreferences(
        mode=mode,
    )

    assert preferences.font_family_for(None) is None


@pytest.mark.parametrize(
    "mode",
    [
        None,
        "",
        "invalid",
        "underline",
        123,
        True,
    ],
)
def test_rejects_invalid_identification_mode(
    mode: Any,
) -> None:
    with pytest.raises(
        ValueError,
        match="Invalid language identification mode",
    ):
        LanguageAppearancePreferences(
            mode=cast(LanguageIdentificationMode, mode),
        )


@pytest.mark.parametrize(
    "field",
    [
        "english_font_family",
        "croatian_font_family",
    ],
)
@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        True,
        "",
        " ",
        " Arial",
        "Arial ",
        "Arial\nGeorgia",
        "Arial\tGeorgia",
        "Arial\x00",
        "A" * 129,
    ],
)
def test_rejects_invalid_font_family(
    field: str,
    value: Any,
) -> None:
    arguments = {field: value}

    with pytest.raises(
        ValueError,
        match="font family",
    ):
        LanguageAppearancePreferences(**arguments)


@pytest.mark.parametrize(
    "font_family",
    [
        "Ubuntu",
        "Arial",
        "Times New Roman",
        "Noto Sans",
        "Noto Serif",
        "DejaVu Sans",
        "Čćžšđ",
        "Noto Sans [Google]",
        "A" * 128,
    ],
)
def test_accepts_valid_font_family(
    font_family,
) -> None:
    preferences = LanguageAppearancePreferences(
        english_font_family=font_family,
        croatian_font_family=font_family,
    )

    assert preferences.english_font_family == font_family
    assert preferences.croatian_font_family == font_family