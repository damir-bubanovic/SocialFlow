from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from socialflow.modules.posts.components.image_thumbnail import (
    load_image_thumbnail,
)
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)


class DestinationPreviewImageGallery(QWidget):
    """Display selected local images in a read-only gallery."""

    def __init__(
        self,
        images: tuple[ImageAttachment, ...],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.thumbnail_labels: list[QLabel] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.heading_label = QLabel(
            f"Selected images ({len(images)})",
            self,
        )

        heading_font = self.heading_label.font()
        heading_font.setBold(True)

        self.heading_label.setFont(heading_font)

        layout.addWidget(self.heading_label)

        self.scroll_area = QScrollArea(self)

        self.scroll_area.setWidgetResizable(True)

        self.scroll_area.setFrameShape(
            QFrame.Shape.NoFrame
        )

        self.scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.scroll_area.setFixedHeight(185)

        container = QWidget()

        image_layout = QHBoxLayout(container)

        image_layout.setContentsMargins(0, 0, 0, 0)
        image_layout.setSpacing(12)

        for attachment in images:
            image_layout.addWidget(
                self._create_image_card(attachment)
            )

        image_layout.addStretch()

        self.scroll_area.setWidget(container)

        layout.addWidget(self.scroll_area)

        self.setVisible(bool(images))

    def _create_image_card(
        self,
        attachment: ImageAttachment,
    ) -> QWidget:
        """Create a thumbnail and filename for one attachment."""
        card = QWidget()
        card.setFixedWidth(160)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        thumbnail = QLabel(card)

        thumbnail.setTextFormat(
            Qt.TextFormat.PlainText
        )

        thumbnail.setFixedSize(160, 140)

        thumbnail.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        pixmap = load_image_thumbnail(
            attachment.path,
            maximum_dimension=140,
        )

        if pixmap.isNull():
            thumbnail.setText(
                "Preview unavailable."
            )

        else:
            thumbnail.setPixmap(pixmap)

        self.thumbnail_labels.append(thumbnail)

        filename_label = QLabel(card)

        filename_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        filename_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        filename_label.setText(
            filename_label.fontMetrics().elidedText(
                attachment.filename,
                Qt.TextElideMode.ElideMiddle,
                150,
            )
        )

        layout.addWidget(thumbnail)
        layout.addWidget(filename_label)

        return card