from dataclasses import dataclass

from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.image_attachment import (
    ImageAttachment,
)


@dataclass(frozen=True, slots=True)
class DestinationContentPreview:
    """Represent the text content prepared for a destination."""

    destination: PublishingDestination
    content: str

    title: str = ""
    is_html: bool = False
    converted_to_plain_text: bool = False

    caption_limit: int | None = None
    caption_error: str | None = None
    validation_warnings: tuple[str, ...] = ()
    images: tuple[ImageAttachment, ...] = ()

    @property
    def character_count(self) -> int:
        """Return the number of characters in the prepared content."""
        return len(self.content)