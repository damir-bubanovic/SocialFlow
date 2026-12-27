from datetime import datetime
from uuid import UUID
from pathlib import Path

from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.rich_text_document import (
    RichTextDocument,
)
from socialflow.modules.posts.models.tag import Tag
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.accounts.repositories.account_serializer import AccountSerializer


class PublicationSerializer:
    """Convert publications to and from JSON-compatible data."""

    @staticmethod
    def to_dict(publication: Publication) -> dict:
        """Convert a publication to JSON-compatible data."""
        data = {
            "id": str(publication.id),
            "account": AccountSerializer.to_dict(publication.account),
            "post": {
                "text": publication.post.text,
                "language": publication.post.language.value,
                "title": publication.post.title,
                "category_ids": list(publication.post.category_ids),
                "tags": [tag.name for tag in publication.post.tags],
                "images": [
                    str(image.path)
                    for image in publication.post.images
                ],
            },
            "published_at": publication.published_at.isoformat(),
        }

        document = publication.post.rich_text

        if document is not None:
            data["post"]["rich_text"] = {
                "plain_text": document.plain_text,
                "html": document.html,
                "format_version": document.format_version,
            }

        return data

    @staticmethod
    def from_dict(data: dict) -> Publication:
        """Create a publication from serialized data."""
        document_data = data["post"].get("rich_text")
        document = None

        if document_data is not None:
            if not isinstance(document_data, dict):
                raise ValueError(
                    "Invalid stored rich-text document."
                )

            document = RichTextDocument(
                plain_text=document_data.get("plain_text"),
                html=document_data.get("html"),
                format_version=document_data.get("format_version"),
            )

        return Publication(
            id=PublicationId(
                UUID(data["id"])
            ),
            account=AccountSerializer.from_dict(data["account"]),
            post=Post(
                text=data["post"]["text"],
                language=Language(data["post"]["language"]),
                rich_text=document,
                title=data["post"].get("title", ""),
                category_ids=tuple(
                    data["post"].get("category_ids", [])
                ),
                tags=tuple(
                    Tag(name=name)
                    for name in data["post"].get("tags", [])
                ),
                images=tuple(
                    ImageAttachment(path=image_path)
                    for path in data["post"].get("images", [])
                    if (image_path := Path(path)).is_file()
                ),
            ),
            published_at=datetime.fromisoformat(
                data["published_at"]
            ),
        )