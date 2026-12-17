from pathlib import Path

from PIL import Image
from PySide6.QtCore import QEvent, Qt, Signal, QSize
from PySide6.QtGui import QImageReader, QPixmap

from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QHBoxLayout,
    QFrame,
)

from socialflow.modules.posts.services.image_validator import ImageValidator
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.ui.icons import set_button_icon


class ImageSelector(QWidget):
    """UI control for selecting images to attach to a post."""
    selection_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self._images: tuple[ImageAttachment, ...] = ()
        self._dialog_generation = 0

        self.select_button = QPushButton("Add images", self)
        set_button_icon(self.select_button, "image-plus")

        self.clear_button = QPushButton("Clear images", self)
        set_button_icon(self.clear_button, "clear")

        self.status_label = QLabel("No images selected.", self)
        self.error_label = QLabel("", self)
        self.error_label.setWordWrap(True)
        self.filenames_label = QLabel("", self)
        self.filenames_label.setWordWrap(True)
        self.preview_layout = QHBoxLayout()

        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(8)
        button_layout.addWidget(self.select_button)
        button_layout.addWidget(self.clear_button)
        button_layout.addStretch()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        layout.addLayout(button_layout)
        layout.addWidget(self.status_label)
        layout.addWidget(self.error_label)
        layout.addWidget(self.filenames_label)
        layout.addLayout(self.preview_layout)

        self.preview_layout.setAlignment(
            Qt.AlignmentFlag.AlignLeft
        )

        self.setSizePolicy(
            self.sizePolicy().horizontalPolicy(),
            self.sizePolicy().Policy.Maximum,
        )

        self.select_button.clicked.connect(self._select_images)
        self.clear_button.clicked.connect(self._clear_images)

    def changeEvent(self, event: QEvent) -> None:
        """Invalidate outstanding dialogs when selection becomes disabled."""
        if (
                event.type() == QEvent.Type.EnabledChange
                and not self.isEnabled()
        ):
            self._dialog_generation += 1

        super().changeEvent(event)

    def selected_images(self) -> tuple[ImageAttachment, ...]:
        """Return the currently selected image attachments."""
        return self._images

    def set_selected_images(
            self,
            images: tuple[ImageAttachment, ...],
    ) -> None:
        """Replace the currently selected image attachments."""
        self._dialog_generation += 1
        self.error_label.clear()
        self._replace_selection(images)

    def _replace_selection(
            self,
            images: tuple[ImageAttachment, ...],
    ) -> None:
        """Refresh the selection and notify only on actual changes."""
        changed = images != self._images

        self._images = images
        self._update_selection_display()

        if changed:
            self.selection_changed.emit()

    def _select_images(self) -> None:
        """Open a file dialog and store the selected image files."""
        if not self.isEnabled():
            return

        dialog_generation = self._dialog_generation

        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select images",
            "",
            "Images (*.jpg *.jpeg *.png *.webp)",
        )

        if (
            not self.isEnabled()
            or dialog_generation != self._dialog_generation
            or not file_paths
        ):
            return

        self.error_label.clear()

        validation_errors: list[str] = []
        selected_images = list(self._images)

        existing_paths = {
            image.path for image in selected_images
        }

        existing_identities: set[tuple[int, int]] = set()

        for image in selected_images:
            try:
                file_stat = image.path.stat()
            except OSError:
                continue

            existing_identities.add(
                (file_stat.st_dev, file_stat.st_ino)
            )

        for file_path in file_paths:
            try:
                path = Path(file_path)

                if path in existing_paths:
                    continue

                attachment = ImageAttachment(path=path)

                file_stat = path.stat()

                identity = (
                    file_stat.st_dev,
                    file_stat.st_ino,
                )

                if identity in existing_identities:
                    continue

                ImageValidator.validate(attachment)


            except (ValueError, OSError) as error:
                validation_errors.append(str(error))
                continue

            selected_images.append(attachment)
            existing_paths.add(path)
            existing_identities.add(identity)

        self.error_label.setText(
            "\n".join(validation_errors)
        )

        self._replace_selection(tuple(selected_images))

    def remove_image(self, image: ImageAttachment) -> None:
        """Remove one image from the current selection."""
        if not self.isEnabled():
            return

        self._replace_selection(
            tuple(
                selected_image
                for selected_image in self._images
                if selected_image != image
            )
        )

    def _clear_images(self) -> None:
        """Remove all currently selected image attachments."""
        if not self.isEnabled():
            return

        self._replace_selection(())

    def _update_selection_display(self) -> None:
        """Refresh selection status, filenames, and previews."""
        if not self._images:
            self.status_label.setText("No images selected.")
            self.filenames_label.clear()
            self._clear_previews()
        else:
            self.status_label.setText(
                f"{len(self._images)} image(s) selected."
            )
            self.filenames_label.setText(
                "\n".join(image.filename for image in self._images)
            )
            self._refresh_previews()

    @staticmethod
    def _load_thumbnail(path: Path) -> QPixmap:
        """Decode an image at bounded thumbnail dimensions."""
        reader = QImageReader(str(path))
        source_size = reader.size()

        if not source_size.isValid():
            return QPixmap()

        width = source_size.width()
        height = source_size.height()

        if width <= 0 or height <= 0:
            return QPixmap()

        maximum_pixels = Image.MAX_IMAGE_PIXELS

        if (
                maximum_pixels is not None
                and width * height > maximum_pixels
        ):
            return QPixmap()

        maximum_dimension = 120
        scale = min(
            1.0,
            maximum_dimension / max(width, height),
        )

        thumbnail_size = QSize(
            max(1, round(width * scale)),
            max(1, round(height * scale)),
        )

        reader.setScaledSize(thumbnail_size)

        image = reader.read()

        if image.isNull():
            return QPixmap()

        return QPixmap.fromImage(image)

    def _refresh_previews(self) -> None:
        """Display thumbnail previews for the selected images."""
        self._clear_previews()

        for image in self._images:
            pixmap = self._load_thumbnail(image.path)

            preview_container = QFrame(self)
            preview_container.setProperty("image_path", str(image.path))

            preview_container_layout = QVBoxLayout(preview_container)

            preview = QLabel(preview_container)

            if pixmap.isNull():
                preview.setText("Preview unavailable.")
            else:
                preview.setPixmap(pixmap)

            remove_button = QPushButton("Remove", preview_container)
            set_button_icon(remove_button, "close")
            remove_button.clicked.connect(
                lambda checked=False, selected_image=image: self.remove_image(
                    selected_image
                )
            )

            preview_container_layout.addWidget(preview)
            preview_container_layout.addWidget(remove_button)

            self.preview_layout.addWidget(preview_container)

    def _clear_previews(self) -> None:
        """Remove all currently displayed image previews."""
        while self.preview_layout.count():
            item = self.preview_layout.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()