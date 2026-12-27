from PySide6.QtGui import (
    QColor,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextDocument,
)

from socialflow.modules.posts.services.language_detector import LanguageDetector
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
)
from socialflow.ui.text_font_catalog import (
    available_text_font_families,
)


class ParagraphLanguageHighlighter(QSyntaxHighlighter):
    """Apply editor-only visual identification of paragraph languages."""

    UNKNOWN = 0
    ENGLISH = 1
    CROATIAN = 2

    def __init__(
        self,
        document: QTextDocument,
        language_detector: LanguageDetector,
    ) -> None:
        super().__init__(document)

        self._language_detector = language_detector

        self._preferences = (
            LanguageAppearancePreferences()
        )

        self._automatic_fonts: dict[Language, str] = {}

    def set_preferences(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Update language appearance without modifying stored text."""
        if preferences == self._preferences:
            return

        self._preferences = preferences
        self._automatic_fonts = {}

        if preferences.mode.shows_font:
            available_families = (
                available_text_font_families()
            )

            for language, fallback in (
                (Language.ENGLISH, "Sans Serif"),
                (Language.CROATIAN, "Serif"),
            ):
                family = preferences.font_family_for(
                    language
                )

                self._automatic_fonts[language] = (
                    family
                    if family is not None
                    and family in available_families
                    else fallback
                )

        self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        """Detect language and apply visual formatting."""
        language = self._language_detector.detect(text)

        if language is Language.ENGLISH:
            self.setCurrentBlockState(self.ENGLISH)

        elif language is Language.CROATIAN:
            self.setCurrentBlockState(self.CROATIAN)

        else:
            self.setCurrentBlockState(self.UNKNOWN)
            return

        self._apply_language_formatting(language)

    def _apply_language_formatting(
        self,
        language: Language,
    ) -> None:
        """Apply automatic styles without overriding manual formatting."""
        block = self.currentBlock()

        family = self._automatic_fonts.get(
            language
        )

        underline_color = (
            "#16a34a"
            if language is Language.ENGLISH
            else "#2563eb"
        )

        iterator = block.begin()

        while not iterator.atEnd():
            fragment = iterator.fragment()

            if fragment.isValid():
                existing_format = (
                    fragment.charFormat()
                )

                visual_format = QTextCharFormat()

                if (
                    family is not None
                    and not existing_format.fontFamilies()
                ):
                    visual_format.setFontFamilies(
                        [family]
                    )

                if (
                    self._preferences.mode.shows_underline
                    and not existing_format.fontUnderline()
                ):
                    visual_format.setUnderlineColor(
                        QColor(underline_color)
                    )

                    visual_format.setUnderlineStyle(
                        QTextCharFormat.UnderlineStyle.SingleUnderline
                    )

                if not visual_format.isEmpty():
                    self.setFormat(
                        fragment.position() - block.position(),
                        fragment.length(),
                        visual_format,
                    )

            iterator += 1