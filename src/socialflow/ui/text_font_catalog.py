from PySide6.QtGui import (
    QFont,
    QFontDatabase,
    QRawFont,
)


_REQUIRED_CHARACTERS = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "abcdefghijklmnopqrstuvwxyz"
    "ČĆŽŠĐčćžšđ"
    "0123456789"
)


def available_text_font_families() -> tuple[str, ...]:
    """Return local fonts suitable for English and Croatian text."""
    families = [
        "Sans Serif",
        "Serif",
    ]

    for family in QFontDatabase.families(
        QFontDatabase.WritingSystem.Latin
    ):
        if (
            not family
            or family in families
            or family != family.strip()
            or not family.isprintable()
            or len(family) > 128
        ):
            continue

        raw_font = QRawFont.fromFont(
            QFont(family)
        )

        if not raw_font.isValid():
            continue

        if all(
            raw_font.supportsCharacter(ord(character))
            for character in _REQUIRED_CHARACTERS
        ):
            families.append(family)

    return tuple(families)