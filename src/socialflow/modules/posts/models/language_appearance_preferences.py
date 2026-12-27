from dataclasses import dataclass
from enum import StrEnum

from socialflow.modules.posts.models.language import Language


class LanguageIdentificationMode(StrEnum):
    """Available visual language identification modes."""

    UNDERLINE = "underline"
    FONT = "font"
    BOTH = "both"

    @property
    def shows_underline(self) -> bool:
        """Return whether colored underlines are enabled."""
        return self in (
            LanguageIdentificationMode.UNDERLINE,
            LanguageIdentificationMode.BOTH,
        )

    @property
    def shows_font(self) -> bool:
        """Return whether language-specific fonts are enabled."""
        return self in (
            LanguageIdentificationMode.FONT,
            LanguageIdentificationMode.BOTH,
        )


@dataclass(frozen=True, slots=True)
class LanguageAppearancePreferences:
    """Store editor-only language appearance preferences."""

    mode: LanguageIdentificationMode = (
        LanguageIdentificationMode.UNDERLINE
    )

    english_font_family: str = "Sans Serif"
    croatian_font_family: str = "Serif"

    def __post_init__(self) -> None:
        if not isinstance(
            self.mode,
            LanguageIdentificationMode,
        ):
            raise ValueError(
                "Invalid language identification mode."
            )

        self._validate_font_family(
            self.english_font_family,
            "English",
        )

        self._validate_font_family(
            self.croatian_font_family,
            "Croatian",
        )

    @staticmethod
    def _validate_font_family(
        font_family: str,
        language_name: str,
    ) -> None:
        """Validate a configured font family."""
        if (
            not isinstance(font_family, str)
            or not font_family.strip()
            or font_family != font_family.strip()
            or not font_family.isprintable()
            or len(font_family) > 128
        ):
            raise ValueError(
                f"Invalid {language_name} font family."
            )

    def font_family_for(
        self,
        language: Language | None,
    ) -> str | None:
        """Return the automatic visual font for a language."""
        if not self.mode.shows_font:
            return None

        if language is Language.ENGLISH:
            return self.english_font_family

        if language is Language.CROATIAN:
            return self.croatian_font_family

        return None