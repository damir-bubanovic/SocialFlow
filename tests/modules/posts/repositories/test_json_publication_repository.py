"""JSON publication repository basic tests."""

import json
from datetime import datetime, timedelta
from uuid import UUID
import pytest
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment

from tests.modules.posts.repositories.json_publication_repository_helpers import (
    create_publication,
)


def test_repository_returns_empty_history_when_file_does_not_exist(
    tmp_path,
) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    assert repository.recent_for_account(account) == ()


def test_repository_persists_publication(tmp_path) -> None:
    file_path = tmp_path / "publications.json"

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account,
        "Hello from SocialFlow",
        datetime(2026, 10, 5, 21, 30),
    )

    repository = JsonPublicationRepository(file_path)
    repository.add(publication)

    reloaded_repository = JsonPublicationRepository(file_path)

    assert reloaded_repository.recent_for_account(account) == (
        publication,
    )


def test_repository_returns_requested_account_only(tmp_path) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    published_at = datetime(2026, 10, 5, 21, 30)

    facebook_publication = create_publication(
        facebook,
        "Facebook post",
        published_at,
        UUID("11111111-1111-1111-1111-111111111111"),
    )
    wordpress_publication = create_publication(
        wordpress,
        "WordPress post",
        published_at,
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    repository.add(facebook_publication)
    repository.add(wordpress_publication)

    assert repository.recent_for_account(facebook) == (
        facebook_publication,
    )


def test_repository_returns_newest_publications_first(tmp_path) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    start = datetime(2026, 10, 5, 21, 0)

    older = create_publication(
        account,
        "Older post",
        start,
        UUID("11111111-1111-1111-1111-111111111111"),
    )
    newer = create_publication(
        account,
        "Newer post",
        start + timedelta(minutes=1),
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    repository.add(older)
    repository.add(newer)

    assert repository.recent_for_account(account) == (
        newer,
        older,
    )


def test_repository_returns_five_publications_by_default(
    tmp_path,
) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    start = datetime(2026, 10, 5, 21, 0)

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


def test_repository_respects_custom_limit(tmp_path) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    start = datetime(2026, 10, 5, 21, 0)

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


@pytest.mark.parametrize("with_image", [False, True])
def test_repository_preserves_wordpress_metadata(
    tmp_path,
    with_image: bool,
) -> None:
    file_path = tmp_path / "publications.json"

    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    images = ()

    if with_image:
        source_path = tmp_path / "photo.png"
        source_path.write_bytes(b"source image")
        images = (ImageAttachment(path=source_path),)

    publication = Publication(
        id=PublicationId(
            UUID("12345678-1234-5678-1234-567812345678")
        ),
        account=account,
        post=Post(
            text="WordPress article content",
            language=Language.ENGLISH,
            images=images,
            title="SocialFlow article",
            category_ids=(12, 34, 56),
        ),
        published_at=datetime(2026, 10, 5, 21, 30),
    )

    repository = JsonPublicationRepository(file_path)
    repository.add(publication)

    reloaded_repository = JsonPublicationRepository(file_path)

    restored_publications = (
        reloaded_repository.recent_for_account(account)
    )

    assert len(restored_publications) == 1

    restored = restored_publications[0]

    assert restored.id == publication.id
    assert restored.account == publication.account
    assert restored.published_at == publication.published_at

    assert restored.post.text == publication.post.text
    assert restored.post.language == publication.post.language
    assert restored.post.title == publication.post.title
    assert restored.post.category_ids == publication.post.category_ids
    assert restored.post.tags == publication.post.tags

    data = json.loads(file_path.read_text(encoding="utf-8"))

    assert data[0]["post"]["title"] == "SocialFlow article"
    assert data[0]["post"]["category_ids"] == [12, 34, 56]

    if with_image:
        assert len(restored.post.images) == 1

        stored_path = restored.post.images[0].path

        assert stored_path != images[0].path
        assert stored_path.read_bytes() == b"source image"
        assert images[0].path.read_bytes() == b"source image"
    else:
        assert restored.post.images == ()

def test_repository_preserves_rich_text(tmp_path) -> None:
    from dataclasses import replace
    from socialflow.modules.posts.models.rich_text_document import (
        RichTextDocument,
    )

    file_path = tmp_path / "publications.json"

    account = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    publication = create_publication(
        account,
        "Formatted article",
        datetime(2026, 12, 21, 12, 0),
    )

    document = RichTextDocument(
        plain_text="Formatted article",
        html="<p><strong>Formatted article</strong></p>",
    )

    publication = replace(
        publication,
        post=replace(
            publication.post,
            rich_text=document,
        ),
    )

    repository = JsonPublicationRepository(file_path)
    repository.add(publication)

    restored_repository = JsonPublicationRepository(file_path)

    assert restored_repository.recent_for_account(account) == (
        publication,
    )