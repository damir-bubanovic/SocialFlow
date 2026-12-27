from PySide6.QtCore import Signal, QSignalBlocker
from PySide6.QtGui import (
    QColor,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
    LanguageIdentificationMode,
)
from socialflow.ui.text_font_catalog import (
    available_text_font_families,
)


class SettingsPage(QWidget):
    """Application settings and editor appearance preview."""

    save_requested = Signal(LanguageAppearancePreferences)

    def __init__(
        self,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self._saved_preferences = (
            LanguageAppearancePreferences()
        )

        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(12)

        appearance_group = QGroupBox(
            "Editor appearance",
            self,
        )

        appearance_group.setMaximumWidth(760)

        appearance_layout = QVBoxLayout(
            appearance_group
        )
        appearance_layout.setSpacing(12)

        form_layout = QFormLayout()
        form_layout.setSpacing(8)

        self.mode_selector = QComboBox(self)

        for label, mode in (
            (
                "Colored underline",
                LanguageIdentificationMode.UNDERLINE,
            ),
            (
                "Different fonts",
                LanguageIdentificationMode.FONT,
            ),
            (
                "Different fonts and colored underline",
                LanguageIdentificationMode.BOTH,
            ),
        ):
            self.mode_selector.addItem(
                label,
                mode.value,
            )

        self._available_font_families = (
            available_text_font_families()
        )

        self.english_font_selector = (
            self._create_font_selector()
        )

        self.croatian_font_selector = (
            self._create_font_selector()
        )

        form_layout.addRow(
            "Language identification:",
            self.mode_selector,
        )

        form_layout.addRow(
            "English (EN) font:",
            self.english_font_selector,
        )

        form_layout.addRow(
            "Croatian (HR) font:",
            self.croatian_font_selector,
        )

        appearance_layout.addLayout(form_layout)

        preview_heading = QLabel("Preview", self)
        font = preview_heading.font()
        font.setBold(True)
        preview_heading.setFont(font)

        appearance_layout.addWidget(
            preview_heading
        )

        self.preview = QTextEdit(self)
        self.preview.setReadOnly(True)
        self.preview.setAcceptRichText(False)
        self.preview.setMinimumHeight(110)
        self.preview.setMaximumHeight(120)

        self.preview.document().setDocumentMargin(
            8.0
        )

        appearance_layout.addWidget(self.preview)

        explanation = QLabel(
            "These preferences affect editor appearance only, "
            "not published content.",
            self,
        )
        explanation.setWordWrap(True)

        appearance_layout.addWidget(explanation)

        self.reset_button = QPushButton(
            "Restore defaults",
            self,
        )

        self.save_button = QPushButton(
            "Save settings",
            self,
        )

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(self.reset_button)
        button_layout.addWidget(self.save_button)

        appearance_layout.addLayout(button_layout)

        main_layout.addWidget(appearance_group)
        main_layout.addStretch()

        self.mode_selector.currentIndexChanged.connect(
            self._update_preview
        )

        self.english_font_selector.currentIndexChanged.connect(
            self._update_preview
        )

        self.croatian_font_selector.currentIndexChanged.connect(
            self._update_preview
        )

        self.reset_button.clicked.connect(
            self._reset_to_defaults
        )

        self.save_button.clicked.connect(
            self._request_save
        )

        self.set_preferences(
            self._saved_preferences
        )

    def _create_font_selector(self) -> QComboBox:
        """Create a selector containing suitable text fonts."""
        selector = QComboBox(self)

        selector.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy
            .AdjustToMinimumContentsLengthWithIcon
        )

        selector.setMinimumContentsLength(18)

        for family in self._available_font_families:
            selector.addItem(
                family,
                family,
            )

        return selector

    @staticmethod
    def _select_font(
        selector: QComboBox,
        family: str,
    ) -> None:
        """Select a saved font without losing unavailable values."""
        index = selector.findData(family)

        if index < 0:
            selector.addItem(
                f"{family} (unavailable for text)",
                family,
            )

            index = selector.count() - 1

        selector.setCurrentIndex(index)

    def preferences(self) -> LanguageAppearancePreferences:
        """Return the preferences currently selected in the form."""
        return LanguageAppearancePreferences(
            mode=LanguageIdentificationMode(
                self.mode_selector.currentData()
            ),
            english_font_family=(
                self.english_font_selector.currentData()
            ),
            croatian_font_family=(
                self.croatian_font_selector.currentData()
            ),
        )

    def set_preferences(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Load saved preferences into the form."""
        self._saved_preferences = preferences

        self._set_controls(preferences)

    def _set_controls(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Update controls without intermediate preview changes."""
        with (
            QSignalBlocker(self.mode_selector),
            QSignalBlocker(self.english_font_selector),
            QSignalBlocker(self.croatian_font_selector),
        ):
            self.mode_selector.setCurrentIndex(
                self.mode_selector.findData(
                    preferences.mode.value
                )
            )

            self._select_font(
                self.english_font_selector,
                preferences.english_font_family,
            )

            self._select_font(
                self.croatian_font_selector,
                preferences.croatian_font_family,
            )

        self._update_preview()

    def _update_preview(self) -> None:
        """Update the preview using the selected language appearance."""
        preferences = self.preferences()

        self.english_font_selector.setEnabled(
            preferences.mode.shows_font
        )

        self.croatian_font_selector.setEnabled(
            preferences.mode.shows_font
        )

        self.save_button.setEnabled(
            preferences != self._saved_preferences
        )

        self.preview.setPlainText(
            "Today we are publishing important news.\n"
            "Danas objavljujemo važnu vijest. Č, ć, ž, š i đ."
        )

        document = self.preview.document()

        for block_number, language, color in (
            (0, Language.ENGLISH, "#16a34a"),
            (1, Language.CROATIAN, "#2563eb"),
        ):
            block = document.findBlockByNumber(
                block_number
            )

            cursor = QTextCursor(block)

            cursor.setPosition(
                block.position() + block.length() - 1,
                QTextCursor.MoveMode.KeepAnchor,
            )

            text_format = QTextCharFormat()
            text_format.setFontPointSize(14.0)

            family = preferences.font_family_for(
                language
            )

            if family is not None:
                if family not in self._available_font_families:
                    family = (
                        "Sans Serif"
                        if language is Language.ENGLISH
                        else "Serif"
                    )

                text_format.setFontFamilies(
                    [family]
                )

            if preferences.mode.shows_underline:
                text_format.setUnderlineColor(
                    QColor(color)
                )

                text_format.setUnderlineStyle(
                    QTextCharFormat.UnderlineStyle.SingleUnderline
                )

            cursor.setCharFormat(text_format)

            block_format = cursor.blockFormat()

            block_format.setBottomMargin(
                8.0 if block_number == 0 else 0.0
            )

            cursor.setBlockFormat(block_format)

    def _reset_to_defaults(self) -> None:
        """Restore default form values without saving them."""
        self._set_controls(
            LanguageAppearancePreferences()
        )

    def _request_save(self) -> None:
        """Request persistence of the selected preferences."""
        self.save_requested.emit(
            self.preferences()
        )