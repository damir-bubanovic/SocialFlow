from dataclasses import dataclass

from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.tag import Tag
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)


@dataclass(frozen=True, slots=True)
class Post:
    """A social media post being composed in SocialFlow."""

    text: str
    language: Language
    images: tuple[ImageAttachment, ...] = ()
    tags: tuple[Tag, ...] = ()
    title: str = ""
    category_ids: tuple[int, ...] = ()
    rich_text: RichTextDocument | None = None

    def __post_init__(self) -> None:
        if self.rich_text is None:
            return

        if not isinstance(self.rich_text, RichTextDocument):
            raise ValueError("Invalid rich-text document.")

        if self.text != self.rich_text.plain_text:
            raise ValueError(
                "Post text does not match rich-text plain text."
            )

    def has_content(self) -> bool:
        """Return whether the post contains text or image content."""
        return bool(self.text.strip()) or bool(self.images)