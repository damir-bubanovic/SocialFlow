from unittest.mock import Mock

from PySide6.QtGui import QFontDatabase

from socialflow.ui import text_font_catalog


def test_catalog_excludes_fonts_without_required_characters(
    qtbot,
    monkeypatch,
) -> None:
    families = Mock(
        return_value=[
            "Complete Text Font",
            "Incomplete Text Font",
            "Invalid Font",
        ]
    )

    monkeypatch.setattr(
        text_font_catalog.QFontDatabase,
        "families",
        families,
    )

    def create_raw_font(font):
        raw_font = Mock()

        raw_font.isValid.return_value = (
            font.family() != "Invalid Font"
        )

        raw_font.supportsCharacter.side_effect = (
            lambda character: not (
                font.family() == "Incomplete Text Font"
                and character == ord("đ")
            )
        )

        return raw_font

    monkeypatch.setattr(
        text_font_catalog.QRawFont,
        "fromFont",
        create_raw_font,
    )

    result = text_font_catalog.available_text_font_families()

    assert result == (
        "Sans Serif",
        "Serif",
        "Complete Text Font",
    )

    families.assert_called_once_with(
        QFontDatabase.WritingSystem.Latin
    )


def test_catalog_provides_generic_fallbacks(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        text_font_catalog.QFontDatabase,
        "families",
        lambda _writing_system: [],
    )

    assert text_font_catalog.available_text_font_families() == (
        "Sans Serif",
        "Serif",
    )