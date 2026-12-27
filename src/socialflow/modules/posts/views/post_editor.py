from collections.abc import Callable
from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QLabel,
    QTextEdit,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
    QLineEdit,
)


from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.language_detector import LanguageDetector
from socialflow.modules.posts.services.paragraph_language_detector import (
    ParagraphLanguageDetector,
)
from socialflow.modules.posts.components.paragraph_language_highlighter import (
    ParagraphLanguageHighlighter,
)
from socialflow.modules.posts.services.post_language_classifier import (
    PostLanguageClassification,
    PostLanguageClassifier,
)
from socialflow.modules.posts.components.content_language_indicator import (
    ContentLanguageIndicator,
)
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.language_appearance_preferences import (
    LanguageAppearancePreferences,
)
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.components.rich_text_editor_document import (
    capture_rich_text_document,
    restore_editor_document,
)
from socialflow.modules.posts.components.rich_text_toolbar import (
    RichTextToolbar,
)
from socialflow.modules.posts.models.publish_request import PublishRequest
from socialflow.modules.posts.components.destination_selector import DestinationSelector
from socialflow.modules.posts.components.image_selector import ImageSelector
from socialflow.modules.posts.components.language_controls import LanguageControls
from socialflow.modules.posts.components.publish_button import PublishButton
from socialflow.modules.posts.components.tag_selector import TagSelector
from socialflow.modules.posts.components.remote_category_selector import (
    RemoteCategorySelector,
)
from socialflow.ui.icons import set_button_icon


class PostEditor(QWidget):
    """Editor for composing post text."""

    publish_requested = Signal(PublishRequest)
    preview_requested = Signal(Post)
    account_selection_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._language_detector = LanguageDetector()
        self._paragraph_language_detector = ParagraphLanguageDetector(
            self._language_detector
        )
        self._post_language_classifier = PostLanguageClassifier(
            self._paragraph_language_detector
        )
        self._manual_language_override = False
        self._publishing_busy = False
        self._facebook_assisted_instagram_enabled: Callable[[], bool] = (
            lambda: False
        )

        self.language_controls = LanguageControls(self)
        self.content_language_indicator = ContentLanguageIndicator(self)
        self.content_language_label = QLabel("Detected content:", self)
        self.content_language_label.setObjectName("contentLanguageLabel")
        self.language_controls.manual_language_selected.connect(
            self._lock_language_selection
        )
        self.destination_selector = DestinationSelector(self)

        self.text_editor = QTextEdit(self)
        self.text_editor.setAcceptRichText(False)
        self.text_editor.setPlaceholderText("Write your post...")
        self.text_editor.setMinimumHeight(180)
        self.rich_text_toolbar = RichTextToolbar(
            editor=self.text_editor,
            parent=self,
        )
        self._paragraph_highlighter = ParagraphLanguageHighlighter(
            self.text_editor.document(),
            self._language_detector,
        )
        self.language_controls.selector.currentIndexChanged.connect(
            self._update_language_visual_marker
        )
        self._update_language_visual_marker()

        self.image_selector = ImageSelector(self)
        self.tag_selector = TagSelector(self)

        self.category_selector = RemoteCategorySelector(self)
        self.category_selector.setEnabled(False)

        self.category_name_input = QLineEdit(self)
        self.category_name_input.setPlaceholderText(
            "Enter a category"
        )

        self._category_input_account: Account | None = None

        self.add_category_button = QPushButton(
            "Add category...",
            self,
        )
        set_button_icon(self.add_category_button, "folder-plus")
        self.add_category_button.setEnabled(False)
        self.add_category_button.setToolTip(
            "Create a WordPress category or subcategory."
        )

        self.category_name_input.returnPressed.connect(
            self.add_category_button.click
        )

        self.preview_button = QPushButton(
            "Preview",
            self,
        )

        set_button_icon(
            self.preview_button,
            "eye",
        )

        self.preview_button.setToolTip(
            "Preview content for WordPress, Facebook "
            "and Instagram before publishing."
        )

        self.preview_button.setEnabled(False)

        self.publish_button = PublishButton(self)

        self.publishing_validation_label = QLabel("", self)
        self.publishing_validation_label.setObjectName(
            "publishingValidationLabel"
        )
        self.publishing_validation_label.setWordWrap(True)
        self.publishing_validation_label.hide()

        self.title_editor = QLineEdit(self)
        self.title_editor.setPlaceholderText(
            "Enter WordPress post title..."
        )
        self.title_heading = QLabel(
            "WordPress title *",
            self,
        )
        self.title_heading.setStyleSheet("font-weight: bold;")
        self.title_heading.hide()
        self.title_editor.hide()

        # Left: shared post content.
        self.composer_panel = QWidget(self)
        composer_layout = QVBoxLayout(self.composer_panel)
        composer_layout.setContentsMargins(8, 8, 8, 8)
        composer_layout.setSpacing(8)

        self.content_heading = QLabel("Post content", self.composer_panel)
        self.images_heading = QLabel("Images", self.composer_panel)
        self.tags_heading = QLabel("Tags", self.composer_panel)
        self.categories_heading = QLabel(
            "WordPress categories",
            self.composer_panel,
        )

        for heading in (
                self.content_heading,
                self.images_heading,
                self.tags_heading,
                self.categories_heading,
        ):
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)

        composer_layout.addWidget(self.title_heading)
        composer_layout.addWidget(self.title_editor)

        composer_layout.addWidget(self.content_heading)
        composer_layout.addWidget(self.rich_text_toolbar)
        composer_layout.addWidget(self.text_editor)

        composer_layout.addWidget(self.images_heading)
        composer_layout.addWidget(self.image_selector)

        composer_layout.addWidget(self.tags_heading)
        composer_layout.addWidget(self.tag_selector)

        self.categories_section = QWidget(self.composer_panel)
        categories_layout = QVBoxLayout(self.categories_section)
        categories_layout.setContentsMargins(0, 20, 0, 0)
        categories_layout.setSpacing(6)

        category_input_layout = QHBoxLayout()
        category_input_layout.setContentsMargins(0, 0, 0, 0)
        category_input_layout.setSpacing(8)
        category_input_layout.addWidget(
            self.category_name_input, 1
        )
        category_input_layout.addWidget(
            self.add_category_button
        )

        category_selector_layout = self.category_selector.layout()

        assert isinstance(
            category_selector_layout,
            QVBoxLayout,
        )

        category_selector_layout.insertLayout(
            1, category_input_layout
        )

        categories_layout.addWidget(self.categories_heading)
        categories_layout.addWidget(self.category_selector)

        self.categories_section.hide()
        composer_layout.addWidget(self.categories_section)

        # Keep the composer sections grouped near the top.
        composer_layout.addStretch()

        # Right: destination and publishing controls.
        self.publishing_panel = QWidget(self)
        publishing_layout = QVBoxLayout(self.publishing_panel)
        publishing_layout.setContentsMargins(8, 8, 8, 8)
        publishing_layout.setSpacing(12)

        self.publishing_heading = QLabel(
            "Publishing",
            self.publishing_panel,
        )
        font = self.publishing_heading.font()
        font.setBold(True)
        self.publishing_heading.setFont(font)

        publishing_layout.addWidget(self.publishing_heading)
        publishing_layout.addWidget(self.destination_selector)
        publishing_layout.addWidget(self.language_controls)

        content_language_layout = QHBoxLayout()
        content_language_layout.setContentsMargins(0, 0, 0, 0)
        content_language_layout.setSpacing(8)
        content_language_layout.addWidget(self.content_language_label)
        content_language_layout.addWidget(
            self.content_language_indicator
        )
        content_language_layout.addStretch()

        publishing_layout.addLayout(content_language_layout)
        publishing_layout.addWidget(self.preview_button)
        publishing_layout.addWidget(self.publish_button)
        publishing_layout.addWidget(self.publishing_validation_label)
        publishing_layout.addStretch()

        # Keep the composer accessible on smaller screens.
        self.composer_scroll = QScrollArea(self)
        self.composer_scroll.setWidgetResizable(True)
        self.composer_scroll.setFrameShape(
            QScrollArea.Shape.NoFrame
        )
        self.composer_scroll.setWidget(self.composer_panel)

        # Resizable two-column desktop layout.
        self.editor_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        self.editor_splitter.setChildrenCollapsible(False)
        self.editor_splitter.addWidget(self.composer_scroll)
        self.editor_splitter.addWidget(self.publishing_panel)
        self.editor_splitter.setStretchFactor(0, 7)
        self.editor_splitter.setStretchFactor(1, 3)
        self.editor_splitter.setSizes([700, 300])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.editor_splitter)

        self.title_editor.textChanged.connect(
            self._update_publish_button
        )
        self.text_editor.textChanged.connect(
            self._update_publish_button
        )
        self.text_editor.textChanged.connect(
            self._detect_language
        )
        self.text_editor.textChanged.connect(
            self._update_language_visual_marker
        )
        self.image_selector.selection_changed.connect(
            self._update_publish_button
        )
        self.preview_button.clicked.connect(
            self._request_preview
        )
        self.publish_button.clicked.connect(
            self._request_publish
        )

        self._update_tag_creation()

    def set_language_appearance_preferences(
        self,
        preferences: LanguageAppearancePreferences,
    ) -> None:
        """Apply visual preferences without changing the draft."""
        with QSignalBlocker(self.text_editor):
            self._paragraph_highlighter.set_preferences(
                preferences
            )

        self.text_editor.viewport().update()

    def set_accounts(self, accounts: tuple[Account, ...]) -> None:
        """Set the accounts available for publishing."""
        self.category_name_input.clear()
        self._category_input_account = None
        self.destination_selector.set_accounts(accounts)

        self.destination_selector.connect_selection_changed(
            self._update_publish_button
        )

        self.destination_selector.connect_selection_changed(
            self._notify_account_selection_changed
        )

        self._update_publish_button()

    def post_text(self) -> str:
        """Return the current post text."""
        return self.text_editor.toPlainText()

    def paragraph_languages(self) -> tuple[Language | None, ...]:
        """Return the detected language of each editor paragraph."""
        return self._paragraph_language_detector.detect(
            self.text_editor.toPlainText()
        )

    def post_language_classification(
            self,
    ) -> PostLanguageClassification:
        """Return the overall language classification of the editor text."""
        return self._post_language_classifier.classify(
            self.text_editor.toPlainText()
        )

    def selected_language(self) -> Language:
        """Return the currently selected post language."""
        return self.language_controls.selected_language()

    def post(self) -> Post:
        """Return the post currently represented by the editor."""
        return Post(
            text=self.text_editor.toPlainText(),
            rich_text=capture_rich_text_document(
                self.text_editor.document(),
            ),
            language=self.language_controls.selected_language(),
            images=self.image_selector.selected_images(),
            tags=self.tag_selector.selected_tags(),
            title=self.title_editor.text().strip(),
            category_ids=(
                self.category_selector.selected_ids()
                if sum(
                    account.destination == PublishingDestination.WORDPRESS
                    for account in self.selected_accounts()
                ) == 1
                else ()
            ),
        )

    def new_post(self) -> None:
        """Clear the current draft and restore automatic language detection."""
        self._manual_language_override = False

        self.title_editor.clear()
        self.text_editor.clear()
        self.image_selector.set_selected_images(())
        self.tag_selector.set_selected_tags(())
        self.category_selector.set_selected_ids(())
        self.category_name_input.clear()

        self.language_controls.set_detected_language(
            Language.CROATIAN
        )

        self._update_publish_button()

    def load_post(self, post: Post) -> None:
        """Load an existing post into the editor."""
        restore_editor_document(
            editor=self.text_editor,
            plain_text=post.text,
            rich_text=post.rich_text,
        )

        self.title_editor.setText(post.title)
        self.language_controls.set_language(post.language)
        self.image_selector.set_selected_images(post.images)
        self.tag_selector.set_selected_tags(post.tags)
        self.category_selector.set_selected_ids(post.category_ids)
        self.category_name_input.clear()

    def publish_request(self) -> PublishRequest:
        """Return the current publishing request."""
        return PublishRequest(
            post=self.post(),
            accounts=self.selected_accounts(),
        )

    def selected_accounts(self) -> tuple[Account, ...]:
        """Return the selected publishing accounts."""
        return self.destination_selector.selected_accounts()

    def _update_tag_creation(self) -> None:
        """Synchronize platform-specific controls with accounts."""
        accounts = self.selected_accounts()

        self.tag_selector.set_creation_enabled(bool(accounts))

        wordpress_accounts = tuple(
            account
            for account in accounts
            if account.destination == PublishingDestination.WORDPRESS
        )

        wordpress_count = len(wordpress_accounts)
        has_wordpress = wordpress_count > 0

        category_account = (
            wordpress_accounts[0]
            if wordpress_count == 1
            else None
        )

        if category_account != self._category_input_account:
            self.category_name_input.clear()
            self._category_input_account = category_account

        self.categories_section.setVisible(has_wordpress)
        self.category_selector.setEnabled(wordpress_count == 1)
        self.add_category_button.setEnabled(wordpress_count == 1)

    def _lock_language_selection(self) -> None:
        """Prevent automatic detection from overriding manual selection."""
        self._manual_language_override = True

    def _update_language_visual_marker(self) -> None:
        """Update the editor border using detected content languages."""
        classification = self.post_language_classification()
        self.content_language_indicator.set_classification(classification)

        border_colors = {
            PostLanguageClassification.ENGLISH: "#16a34a",
            PostLanguageClassification.CROATIAN: "#2563eb",
            PostLanguageClassification.MIXED: "#9333ea",
            PostLanguageClassification.UNKNOWN: "#6b7280",
        }

        border_color = border_colors[classification]

        language_codes = {
            PostLanguageClassification.ENGLISH: "en",
            PostLanguageClassification.CROATIAN: "hr",
            PostLanguageClassification.MIXED: "mixed",
            PostLanguageClassification.UNKNOWN: "unknown",
        }

        self.text_editor.setProperty(
            "postLanguage",
            language_codes[classification],
        )

        self.text_editor.setStyleSheet(
            f"""
            QTextEdit {{
                border: 1px solid palette(mid);
                border-left: 4px solid {border_color};
                border-radius: 4px;
                padding: 6px;
            }}
            """
        )

        style = self.text_editor.style()
        style.unpolish(self.text_editor)
        style.polish(self.text_editor)
        self.text_editor.update()

    def _detect_language(self) -> None:
        """Update language automatically unless manually overridden."""
        if self._manual_language_override:
            return

        detected_language = self._language_detector.detect(
            self.text_editor.toPlainText()
        )

        if detected_language is not None:
            self.language_controls.set_detected_language(
                detected_language
            )

    def set_publishing_busy(self, busy: bool) -> None:
        """Synchronize editor availability with the publishing workflow."""
        self._publishing_busy = busy
        self.image_selector.setEnabled(not busy)
        self._update_publish_button()

    def set_facebook_assisted_instagram_enabled(
            self,
            enabled: bool | Callable[[], bool],
    ) -> None:
        """Configure Facebook-assisted Instagram publishing validation."""
        if isinstance(enabled, bool):
            self._facebook_assisted_instagram_enabled = lambda: enabled
        else:
            self._facebook_assisted_instagram_enabled = enabled

        self._update_publish_button()

    def is_facebook_assisted_instagram_enabled(self) -> bool:
        """Resolve the current Facebook-assisted publishing configuration."""
        return self._facebook_assisted_instagram_enabled()

    def _facebook_assisted_instagram_validation_message(
            self,
            request: PublishRequest,
    ) -> str:
        """Return the Facebook-assisted Instagram validation message."""
        if not self.is_facebook_assisted_instagram_enabled():
            return ""

        instagram_selected = any(
            account.destination is PublishingDestination.INSTAGRAM
            for account in request.accounts
        )

        if not instagram_selected:
            return ""

        facebook_count = sum(
            account.destination is PublishingDestination.FACEBOOK
            for account in request.accounts
        )

        if facebook_count != 1:
            return (
                "Instagram publishing requires exactly one Facebook Page."
            )

        if len(request.post.images) != 1:
            return "Instagram publishing requires exactly one image."

        return ""

    def _can_publish(self, request: PublishRequest) -> bool:
        """Return whether the current publishing request is valid."""
        wordpress_selected = any(
            account.destination is PublishingDestination.WORDPRESS
            for account in request.accounts
        )

        title_valid = (
            not wordpress_selected
            or bool(request.post.title.strip())
        )

        return (
            not self._publishing_busy
            and request.post.has_content()
            and bool(request.accounts)
            and title_valid
            and not self._facebook_assisted_instagram_validation_message(
                request
            )
        )

    def _wordpress_selected(self) -> bool:
        """Return whether a selected destination is WordPress."""
        return any(
            account.destination is PublishingDestination.WORDPRESS
            for account in self.selected_accounts()
        )

    def _update_publish_button(self) -> None:
        """Synchronize publishing controls with the current post state."""
        wordpress_selected = self._wordpress_selected()

        self.title_heading.setVisible(wordpress_selected)
        self.title_editor.setVisible(wordpress_selected)

        request = self.publish_request()

        self.preview_button.setEnabled(
            not self._publishing_busy
            and (
                request.post.has_content()
                or bool(request.post.title.strip())
            )
        )

        validation_message = (
            self._facebook_assisted_instagram_validation_message(
                request
            )
        )

        self.publishing_validation_label.setText(validation_message)
        self.publishing_validation_label.setVisible(
            bool(validation_message)
        )

        self.publish_button.set_post_available(
            self._can_publish(request)
        )

    def _notify_account_selection_changed(
        self,
        *_args: object,
    ) -> None:
        """Notify listeners that the selected accounts changed."""
        self._update_tag_creation()
        self.account_selection_changed.emit()

    def _request_preview(self) -> None:
        """Request an offline preview of the current draft."""
        if self._publishing_busy:
            return

        post = self.post()

        if post.has_content() or post.title.strip():
            self.preview_requested.emit(post)

    def _request_publish(self) -> None:
        """Emit the current publishing request."""
        request = self.publish_request()

        if self._can_publish(request):
            self.publish_requested.emit(request)
