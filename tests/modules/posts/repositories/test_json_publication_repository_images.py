"""JSON publication repository images tests."""

import json
from datetime import (
    datetime,
)
from uuid import UUID
from socialflow.modules.accounts.models.account import Account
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


def test_repository_preserves_images_after_original_is_deleted(
    tmp_path,
) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"original image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with image",
        datetime(2026, 10, 5, 21, 30),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=source),),
        ),
        published_at=original.published_at,
    )

    file_path = tmp_path / "publications.json"

    repository = JsonPublicationRepository(file_path)
    repository.add(publication)

    source.unlink()

    reloaded = JsonPublicationRepository(file_path)
    history = reloaded.recent_for_account(account)

    assert len(history) == 1
    assert len(history[0].post.images) == 1

    stored_image = history[0].post.images[0]

    assert stored_image.path.is_file()
    assert stored_image.path.read_bytes() == (
        b"original image content"
    )
    assert stored_image.path != source


def test_repository_loads_publication_when_stored_image_is_missing(
    tmp_path,
) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with missing image",
        datetime(2026, 10, 8, 15, 0),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=source),),
        ),
        published_at=original.published_at,
    )

    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

    repository.add(publication)

    history = repository.recent_for_account(account)

    assert len(history) == 1
    assert len(history[0].post.images) == 1

    managed_image = history[0].post.images[0].path
    managed_image.unlink()

    reloaded_repository = JsonPublicationRepository(file_path)
    recovered_history = reloaded_repository.recent_for_account(
        account
    )

    assert len(recovered_history) == 1

    recovered = recovered_history[0]

    assert recovered.id == publication.id
    assert recovered.post.text == publication.post.text
    assert recovered.post.language == publication.post.language
    assert recovered.post.images == ()
    assert recovered.account == publication.account
    assert recovered.published_at == publication.published_at


def test_adding_publication_preserves_existing_missing_image_paths(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"
    missing_image = tmp_path / "deleted.png"

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    first = create_publication(
        account,
        "Original publication",
        datetime(2026, 10, 5, 21, 30),
    )

    repository = JsonPublicationRepository(file_path)
    repository.add(first)

    data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    data[0]["post"]["images"] = [str(missing_image)]

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    second = create_publication(
        account,
        "Second publication",
        datetime(2026, 10, 8, 16, 0),
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    repository.add(second)

    saved_data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    assert len(saved_data) == 2
    assert saved_data[0]["post"]["images"] == [
        str(missing_image)
    ]
    assert saved_data[1]["post"]["text"] == (
        "Second publication"
    )


def test_repository_detects_missing_publication_images(
    tmp_path,
) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with image",
        datetime(2026, 10, 8, 16, 0),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=source),),
        ),
        published_at=original.published_at,
    )

    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )
    repository.add(publication)

    stored = repository.recent_for_account(account)[0]
    stored_path = stored.post.images[0].path

    stored_path.unlink()

    missing = repository.missing_images_for_publication(
        publication.id
    )

    assert missing == (stored_path,)


def test_repository_returns_no_missing_images_when_files_exist(
    tmp_path,
) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"image content")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with image",
        datetime(2026, 10, 8, 16, 0),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(ImageAttachment(path=source),),
        ),
        published_at=original.published_at,
    )

    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )
    repository.add(publication)

    assert repository.missing_images_for_publication(
        publication.id
    ) == ()


def test_repository_returns_no_missing_images_for_unknown_id(
    tmp_path,
) -> None:
    repository = JsonPublicationRepository(
        tmp_path / "publications.json"
    )

    unknown_id = PublicationId(
        UUID("99999999-9999-9999-9999-999999999999")
    )

    assert repository.missing_images_for_publication(
        unknown_id
    ) == ()
