from dataclasses import dataclass
from pathlib import Path

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.image_attachment import ImageAttachment


@dataclass(frozen=True, slots=True)
class PreparedImage:
    """An image prepared for a specific publishing destination."""

    source: ImageAttachment
    destination: PublishingDestination
    path: Path

    def __post_init__(self) -> None:
        """Validate prepared image field types."""
        if not isinstance(self.source, ImageAttachment):
            raise TypeError(
                "Prepared image source must be an ImageAttachment."
            )

        if not isinstance(self.destination, PublishingDestination):
            raise TypeError(
                "Prepared image destination must be a PublishingDestination."
            )

        if not isinstance(self.path, Path):
            raise TypeError(
                "Prepared image path must be a Path."
            )
