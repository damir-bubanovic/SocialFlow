"""Shared JSON publication repository test helpers."""

from datetime import (
    datetime,
)
from uuid import UUID
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId


def create_publication(
    account: Account,
    text: str,
    published_at: datetime,
    publication_id: UUID | None = None,
) -> Publication:
    return Publication(
        id=PublicationId(
            publication_id
            or UUID("12345678-1234-5678-1234-567812345678")
        ),
        account=account,
        post=Post(
            text=text,
            language=Language.ENGLISH,
        ),
        published_at=published_at,
    )
