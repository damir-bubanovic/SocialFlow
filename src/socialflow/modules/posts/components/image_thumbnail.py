from pathlib import Path

from PIL import Image
from PySide6.QtCore import QSize
from PySide6.QtGui import QImageReader, QPixmap


def load_image_thumbnail(
    path: Path,
    maximum_dimension: int = 120,
) -> QPixmap:
    """Decode a local image at bounded thumbnail dimensions."""
    if maximum_dimension <= 0:
        raise ValueError(
            "Thumbnail dimensions must be positive."
        )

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