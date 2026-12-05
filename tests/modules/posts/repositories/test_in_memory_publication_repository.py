from datetime import datetime, timedelta
from uuid import UUID
import pytest

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)


def create_publication(
    account: Account,
    text: str,
    published_at: datetime,
    publication_id: UUID,
) -> Publication:
    return Publication(
        id=PublicationId(publication_id),
        account=account,
        post=Post(
            text=text,
            language=Language.ENGLISH,
        ),
        published_at=published_at,
    )


def test_repository_returns_publications_for_requested_account_only() -> None:
    repository = InMemoryPublicationRepository()

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    now = datetime(2026, 10, 5, 20, 0)

    facebook_publication = create_publication(
        facebook,
        "Facebook post",
        now,
        UUID("11111111-1111-1111-1111-111111111111"),
    )
    wordpress_publication = create_publication(
        wordpress,
        "WordPress post",
        now,
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    repository.add(facebook_publication)
    repository.add(wordpress_publication)

    assert repository.recent_for_account(facebook) == (
        facebook_publication,
    )


def test_repository_returns_newest_publications_first() -> None:
    repository = InMemoryPublicationRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    now = datetime(2026, 10, 5, 20, 0)

    older = create_publication(
        account,
        "Older post",
        now,
        UUID("11111111-1111-1111-1111-111111111111"),
    )
    newer = create_publication(
        account,
        "Newer post",
        now + timedelta(minutes=1),
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    repository.add(older)
    repository.add(newer)

    assert repository.recent_for_account(account) == (
        newer,
        older,
    )


def test_repository_returns_five_publications_by_default() -> None:
    repository = InMemoryPublicationRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    start = datetime(2026, 10, 5, 20, 0)

    publication_ids = (
        UUID("00000000-0000-0000-0000-000000000001"),
        UUID("00000000-0000-0000-0000-000000000002"),
        UUID("00000000-0000-0000-0000-000000000003"),
        UUID("00000000-0000-0000-0000-000000000004"),
        UUID("00000000-0000-0000-0000-000000000005"),
        UUID("00000000-0000-0000-0000-000000000006"),
    )

    publications = [
        create_publication(
            account,
            f"Post {index}",
            start + timedelta(minutes=index),
            publication_ids[index],
        )
        for index in range(6)
    ]

    for publication in publications:
        repository.add(publication)

    assert repository.recent_for_account(account) == tuple(
        reversed(publications[1:])
    )


def test_repository_respects_custom_limit() -> None:
    repository = InMemoryPublicationRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    start = datetime(2026, 10, 5, 20, 0)

    publication_ids = (
        UUID("00000000-0000-0000-0000-000000000001"),
        UUID("00000000-0000-0000-0000-000000000002"),
        UUID("00000000-0000-0000-0000-000000000003"),
    )

    publications = [
        create_publication(
            account,
            f"Post {index}",
            start + timedelta(minutes=index),
            publication_ids[index],
        )
        for index in range(3)
    ]

    for publication in publications:
        repository.add(publication)

    assert repository.recent_for_account(
        account,
        limit=2,
    ) == (
        publications[2],
        publications[1],
    )

def test_repository_detects_missing_publication_images(tmp_path) -> None:
    image_path = tmp_path / "deleted.png"
    image_path.write_bytes(b"image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with missing image",
        datetime(2026, 10, 8, 16, 0),
        UUID("11111111-1111-1111-1111-111111111111"),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=image_path),),
        ),
        published_at=original.published_at,
    )

    repository = InMemoryPublicationRepository()
    repository.add(publication)

    image_path.unlink()

    assert repository.missing_images_for_publication(
        publication.id
    ) == (image_path,)


def test_repository_returns_no_missing_images_when_files_exist(
    tmp_path,
) -> None:
    image_path = tmp_path / "existing.png"
    image_path.write_bytes(b"image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with existing image",
        datetime(2026, 10, 8, 16, 0),
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=image_path),),
        ),
        published_at=original.published_at,
    )

    repository = InMemoryPublicationRepository()
    repository.add(publication)

    assert repository.missing_images_for_publication(
        publication.id
    ) == ()


def test_repository_returns_no_missing_images_for_unknown_id() -> None:
    repository = InMemoryPublicationRepository()

    unknown_id = PublicationId(
        UUID("99999999-9999-9999-9999-999999999999")
    )

    assert repository.missing_images_for_publication(
        unknown_id
    ) == ()

@pytest.mark.parametrize(
    "duplicate_kind",
    ("same_publication", "same_account", "different_account"),
)
def test_repository_rejects_duplicate_publication_id(
    duplicate_kind: str,
) -> None:
    repository = InMemoryPublicationRepository()

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication_id = UUID(
        "11111111-1111-1111-1111-111111111111"
    )

    published_at = datetime(2026, 10, 5, 21, 30)

    original = create_publication(
        account,
        "Original publication",
        published_at,
        publication_id,
    )

    repository.add(original)

    duplicate_account = account

    if duplicate_kind == "different_account":
        duplicate_account = Account(
            name="Main WordPress",
            destination=PublishingDestination.WORDPRESS,
        )

    if duplicate_kind == "same_publication":
        duplicate = original
    else:
        duplicate = create_publication(
            duplicate_account,
            "Duplicate publication",
            published_at + timedelta(minutes=1),
            publication_id,
        )

    with pytest.raises(ValueError, match="Duplicate publication ID"):
        repository.add(duplicate)

    assert repository.recent_for_account(account) == (
        original,
    )

    if duplicate_kind == "different_account":
        assert repository.recent_for_account(
            duplicate_account
        ) == ()