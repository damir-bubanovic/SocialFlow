from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.destination_content_preview import (
    DestinationContentPreview,
)
from socialflow.modules.posts.components.destination_preview_image_gallery import (
    DestinationPreviewImageGallery,
)


class OfflinePreviewBrowser(QTextBrowser):
    """Display preview content without loading external resources."""

    def __init__(
        self,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.setReadOnly(True)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)

    def loadResource(
        self,
        _resource_type: int,
        _name: QUrl,
    ) -> None:
        """Prevent loading local or remote resources."""
        return None


class DestinationPreviewPanel(QWidget):
    """Display prepared content for one publishing destination."""

    def __init__(
        self,
        preview: DestinationContentPreview,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        self.title_label = QLabel(self)
        self.title_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.title_label.setWordWrap(True)

        font = self.title_label.font()
        font.setBold(True)
        font.setPointSize(16)

        self.title_label.setFont(font)

        layout.addWidget(self.title_label)

        self.content_browser = OfflinePreviewBrowser(
            self
        )

        self.content_browser.document().setDocumentMargin(
            12.0
        )

        layout.addWidget(
            self.content_browser,
            1,
        )

        self.image_gallery = DestinationPreviewImageGallery(
            preview.images,
            self,
        )

        layout.addWidget(self.image_gallery)

        self.format_note = QLabel(self)

        self.format_note.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.format_note.setWordWrap(True)

        layout.addWidget(self.format_note)

        self.validation_warning_label = QLabel(self)

        self.validation_warning_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.validation_warning_label.setWordWrap(True)

        self.validation_warning_label.setStyleSheet(
            "color: #b45309; font-weight: bold;"
            "padding: 4px 0;"
        )

        layout.addWidget(self.validation_warning_label)

        self.caption_count_label = QLabel(self)

        layout.addWidget(
            self.caption_count_label
        )

        self.caption_error_label = QLabel(self)
        self.caption_error_label.setTextFormat(
            Qt.TextFormat.PlainText
        )
        self.caption_error_label.setWordWrap(True)

        error_font = self.caption_error_label.font()
        error_font.setBold(True)
        self.caption_error_label.setFont(error_font)

        self.caption_error_label.setStyleSheet(
            "color: #dc2626;"
        )

        layout.addWidget(
            self.caption_error_label
        )

        self._display_preview(preview)

    def _display_preview(
        self,
        preview: DestinationContentPreview,
    ) -> None:
        """Display content and applicable destination information."""
        self.validation_warning_label.setText(
            "\n".join(preview.validation_warnings)
        )

        self.validation_warning_label.setVisible(
            bool(preview.validation_warnings)
        )
        is_wordpress = (
            preview.destination
            is PublishingDestination.WORDPRESS
        )

        if is_wordpress:
            self.title_label.setText(
                preview.title or "No title"
            )

            self.title_label.show()

            self.format_note.setText(
                "The final appearance depends on "
                "your WordPress theme."
            )

        else:
            self.title_label.hide()

            if preview.converted_to_plain_text:
                self.format_note.setText(
                    "Rich-text formatting has been "
                    "converted to plain text."
                )
            else:
                self.format_note.clear()

        if is_wordpress and preview.is_html:
            self.content_browser.setHtml(
                preview.content
            )
        else:
            self.content_browser.setPlainText(
                preview.content
            )

        self.format_note.setVisible(
            bool(self.format_note.text())
        )

        if preview.caption_limit is not None:
            self.caption_count_label.setText(
                f"{preview.character_count} / "
                f"{preview.caption_limit} characters"
            )

            self.caption_count_label.show()

        else:
            self.caption_count_label.hide()

        self.caption_error_label.setText(
            preview.caption_error or ""
        )

        self.caption_error_label.setVisible(
            preview.caption_error is not None
        )


class DestinationPreviewDialog(QDialog):
    """Display offline publication previews."""

    def __init__(
        self,
        previews: tuple[DestinationContentPreview, ...],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        if not previews:
            raise ValueError(
                "At least one destination preview is required."
            )

        self.setWindowTitle("Publication preview")

        self.setMinimumSize(420, 300)
        self.resize(760, 520)

        layout = QVBoxLayout(self)

        self.tabs = QTabWidget(self)

        for preview in previews:
            panel = DestinationPreviewPanel(
                preview,
                self.tabs,
            )

            self.tabs.addTab(
                panel,
                preview.destination.display_name,
            )

        layout.addWidget(self.tabs, 1)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Close,
            parent=self,
        )

        self.buttons.rejected.connect(
            self.reject
        )

        layout.addWidget(self.buttons)