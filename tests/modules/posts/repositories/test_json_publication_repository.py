import json
import os
import stat
from datetime import datetime, timedelta
from uuid import UUID
import pytest
from unittest.mock import patch
from pathlib import Path
from os import replace

from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.account_id import AccountId
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.modules.posts.models.image_attachment import ImageAttachment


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


def test_repository_migrates_legacy_publication_without_id(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"

    legacy_data = [
        {
            "account": {
                "name": "Main Facebook",
                "destination": "facebook",
            },
            "post": {
                "text": "Legacy publication",
                "language": "EN",
            },
            "published_at": "2026-10-05T21:30:00",
        }
    ]

    file_path.write_text(
        json.dumps(
            legacy_data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
        id=AccountId(UUID(int=0)),
    )

    repository = JsonPublicationRepository(file_path)

    first_load = repository.recent_for_account(account)

    assert len(first_load) == 1
    assert isinstance(first_load[0].id, PublicationId)

    migrated_data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    assert "id" in migrated_data[0]
    assert migrated_data[0]["id"] == str(first_load[0].id)

    reloaded_repository = JsonPublicationRepository(file_path)
    second_load = reloaded_repository.recent_for_account(account)

    assert len(second_load) == 1
    assert second_load[0].id == first_load[0].id
    assert second_load[0] == first_load[0]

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

def test_repository_removes_copied_images_when_save_fails(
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

    with patch.object(
            repository,
            "_write_data",
            side_effect=OSError("Simulated save failure"),
    ):
        with pytest.raises(OSError, match="Simulated save failure"):
            repository.add(publication)

    managed_directory = tmp_path / "publication_images"

    assert not list(managed_directory.glob("*"))
    assert source.is_file()

def test_repository_preserves_existing_json_when_replace_fails(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    repository = JsonPublicationRepository(file_path)

    first = create_publication(
        account,
        "Original publication",
        datetime(2026, 10, 5, 21, 30),
    )

    repository.add(first)

    original_content = file_path.read_text(encoding="utf-8")

    second = create_publication(
        account,
        "New publication",
        datetime(2026, 10, 6, 10, 0),
        UUID("22222222-2222-2222-2222-222222222222"),
    )

    with patch(
        "socialflow.modules.posts.repositories.json_publication_repository.os.replace",
        side_effect=OSError("Simulated replace failure"),
    ):
        with pytest.raises(
            OSError,
            match="Simulated replace failure",
        ):
            repository.add(second)

    assert file_path.read_text(encoding="utf-8") == (
        original_content
    )

    assert not list(tmp_path.glob(".publications_*.tmp"))

def test_repository_rolls_back_when_second_image_copy_fails(
    tmp_path,
) -> None:
    first_path = tmp_path / "first.png"
    second_path = tmp_path / "second.png"

    first_path.write_bytes(b"first image")
    second_path.write_bytes(b"second image")

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(
        account,
        "Post with two images",
        datetime(2026, 10, 8, 15, 0),
    )

    publication = Publication(
        id=original.id,
        account=original.account,
        post=Post(
            text=original.post.text,
            language=original.post.language,
            images=(
                ImageAttachment(path=first_path),
                ImageAttachment(path=second_path),
            ),
        ),
        published_at=original.published_at,
    )

    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

    original_store = repository._image_storage.store_owned
    calls = 0

    def failing_store(image):
        nonlocal calls
        calls += 1

        if calls == 2:
            raise OSError("Second image copy failed")

        return original_store(image)

    with patch.object(
            repository._image_storage,
            "store_owned",
            side_effect=failing_store,
    ):
        with pytest.raises(
            OSError,
            match="Second image copy failed",
        ):
            repository.add(publication)

    managed_directory = tmp_path / "publication_images"

    assert not list(managed_directory.glob("*"))
    assert first_path.is_file()
    assert second_path.is_file()
    assert not file_path.exists()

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

def test_legacy_migration_preserves_missing_image_paths(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"
    missing_image = tmp_path / "deleted.png"

    legacy_record = {
        "account": {
            "name": "Main Facebook",
            "destination": "facebook",
        },
        "post": {
            "text": "Legacy post with missing image",
            "language": "EN",
            "tags": [],
            "images": [str(missing_image)],
        },
        "published_at": "2026-10-05T21:30:00",
    }

    file_path.write_text(
        json.dumps([legacy_record]),
        encoding="utf-8",
    )

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
        id=AccountId(UUID(int=0)),
    )

    history = repository.recent_for_account(account)

    assert len(history) == 1
    assert history[0].post.images == ()

    saved_data = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    assert "id" in saved_data[0]
    assert saved_data[0]["post"]["images"] == [
        str(missing_image)
    ]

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

def test_migrated_publication_remains_accessible_after_account_rename(
    tmp_path,
) -> None:
    from socialflow.modules.accounts.repositories.json_account_repository import (
        JsonAccountRepository,
    )

    account_repository = JsonAccountRepository(
        tmp_path / "accounts.json"
    )

    original_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    account_repository.add(original_account)

    file_path = tmp_path / "publications.json"

    legacy_data = [
        {
            "id": "12345678-1234-5678-1234-567812345678",
            "account": {
                "name": "Main Facebook",
                "destination": "facebook",
            },
            "post": {
                "text": "Legacy publication",
                "language": "EN",
            },
            "published_at": "2026-10-05T21:30:00",
        }
    ]

    file_path.write_text(
        json.dumps(legacy_data),
        encoding="utf-8",
    )

    publication_repository = JsonPublicationRepository(
        file_path,
        account_repository=account_repository,
    )

    # Load history to trigger migration.
    original_history = publication_repository.recent_for_account(
        original_account
    )

    assert len(original_history) == 1

    renamed_account = Account(
        name="Renamed Facebook",
        destination=PublishingDestination.FACEBOOK,
        id=original_account.id,
    )

    account_repository.update(original_account, renamed_account)

    # Reopen the repository to simulate restarting SocialFlow.
    reloaded_repository = JsonPublicationRepository(
        file_path,
        account_repository=account_repository,
    )

    renamed_history = reloaded_repository.recent_for_account(
        renamed_account
    )

    assert len(renamed_history) == 1
    assert renamed_history[0].account.id == original_account.id
    assert renamed_history[0].post.text == "Legacy publication"

    stored = json.loads(file_path.read_text(encoding="utf-8"))

    assert stored[0]["account"]["id"] == str(original_account.id)

def test_legacy_publication_without_matching_account_is_not_assigned_id(
    tmp_path,
) -> None:
    from socialflow.modules.accounts.repositories.json_account_repository import (
        JsonAccountRepository,
    )

    account_repository = JsonAccountRepository(
        tmp_path / "accounts.json"
    )

    file_path = tmp_path / "publications.json"

    legacy_record = {
        "id": "12345678-1234-5678-1234-567812345678",
        "account": {
            "name": "Deleted Facebook Account",
            "destination": "facebook",
        },
        "post": {
            "text": "Historical publication",
            "language": "EN",
        },
        "published_at": "2026-10-05T21:30:00",
    }

    file_path.write_text(
        json.dumps([legacy_record]),
        encoding="utf-8",
    )

    repository = JsonPublicationRepository(
        file_path,
        account_repository=account_repository,
    )

    publications = repository._load()

    assert len(publications) == 1
    assert publications[0].account.id.value.int == 0

    stored = json.loads(file_path.read_text(encoding="utf-8"))

    assert "id" not in stored[0]["account"]
    assert stored[0]["post"]["text"] == "Historical publication"

def test_legacy_publication_is_not_migrated_when_account_match_is_ambiguous(
    tmp_path,
) -> None:
    from socialflow.modules.accounts.repositories.json_account_repository import (
        JsonAccountRepository,
    )

    account_repository = JsonAccountRepository(
        tmp_path / "accounts.json"
    )

    first_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    second_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    assert first_account.id != second_account.id

    account_repository.add(first_account)
    account_repository.add(second_account)

    file_path = tmp_path / "publications.json"

    legacy_record = {
        "id": "12345678-1234-5678-1234-567812345678",
        "account": {
            "name": "Main Facebook",
            "destination": "facebook",
        },
        "post": {
            "text": "Ambiguous legacy publication",
            "language": "EN",
        },
        "published_at": "2026-10-05T21:30:00",
    }

    file_path.write_text(
        json.dumps([legacy_record]),
        encoding="utf-8",
    )

    repository = JsonPublicationRepository(
        file_path,
        account_repository=account_repository,
    )

    publications = repository._load()

    assert len(publications) == 1
    assert publications[0].account.id.value.int == 0

    stored = json.loads(file_path.read_text(encoding="utf-8"))

    assert "id" not in stored[0]["account"]
    assert stored[0]["post"]["text"] == "Ambiguous legacy publication"
    assert repository.recent_for_account(first_account) == ()
    assert repository.recent_for_account(second_account) == ()

@pytest.mark.parametrize(
    "duplicate_kind",
    ("same_publication", "same_account", "different_account"),
)
def test_repository_rejects_duplicate_publication_id(
    tmp_path,
    duplicate_kind: str,
) -> None:
    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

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
    original_data = file_path.read_bytes()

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

    assert file_path.read_bytes() == original_data

    reloaded_repository = JsonPublicationRepository(file_path)

    assert reloaded_repository.recent_for_account(account) == (
        original,
    )

    if duplicate_kind == "different_account":
        assert reloaded_repository.recent_for_account(
            duplicate_account
        ) == ()

def test_repository_rejects_duplicate_before_copying_images(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"
    storage_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication_id = PublicationId(
        UUID("11111111-1111-1111-1111-111111111111")
    )

    source = tmp_path / "original.png"
    source.write_bytes(b"original image")

    original = Publication(
        id=publication_id,
        account=account,
        post=Post(
            text="Original publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 21, 30),
    )

    repository.add(original)

    original_data = file_path.read_bytes()

    original_images = {
        path.name: path.read_bytes()
        for path in storage_directory.iterdir()
    }

    assert len(original_images) == 1

    duplicate_source = tmp_path / "duplicate.png"
    duplicate_source.write_bytes(b"duplicate image")

    duplicate = Publication(
        id=publication_id,
        account=account,
        post=Post(
            text="Duplicate publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=duplicate_source),),
        ),
        published_at=datetime(2026, 10, 6, 10, 0),
    )

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.PublicationImageStorage.store_owned",
        side_effect=AssertionError(
            "Duplicate publication must not copy images."
        ),
    ) as store:
        with pytest.raises(
            ValueError,
            match="Duplicate publication ID",
        ):
            repository.add(duplicate)

        store.assert_not_called()

    assert file_path.read_bytes() == original_data

    assert {
        path.name: path.read_bytes()
        for path in storage_directory.iterdir()
    } == original_images

    assert source.read_bytes() == b"original image"
    assert duplicate_source.read_bytes() == b"duplicate image"

@pytest.mark.parametrize(
    "failed_rollback_index",
    (0, 1, 2),
)
def test_repository_isolates_unexpected_rollback_failure(
    tmp_path,
    monkeypatch,
    caplog,
    failed_rollback_index: int,
) -> None:
    account = Account(
        name="Test account",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    sources = tuple(
        tmp_path / f"photo_{index}.png"
        for index in range(3)
    )

    for source in sources:
        source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=tuple(
                ImageAttachment(path=source)
                for source in sources
            ),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    persistence_error = OSError(
        "Simulated persistence failure"
    )

    rollback_error = RuntimeError(
        "Simulated unexpected rollback failure"
    )

    original_rollback = repository._image_storage.rollback
    attempted_paths = []

    def failing_write(_data):
        raise persistence_error

    def controlled_rollback(image, identity):
        attempted_paths.append(image.path)

        if len(attempted_paths) - 1 == failed_rollback_index:
            raise rollback_error

        original_rollback(image, identity)

    monkeypatch.setattr(
        repository,
        "_write_data",
        failing_write,
    )

    monkeypatch.setattr(
        repository._image_storage,
        "rollback",
        controlled_rollback,
    )

    with pytest.raises(OSError) as exc_info:
        repository.add(publication)

    assert exc_info.value is persistence_error

    assert len(attempted_paths) == 3
    assert len(set(attempted_paths)) == 3

    failed_path = attempted_paths[failed_rollback_index]

    assert set(managed_directory.iterdir()) == {
        existing_image,
        failed_path,
    }

    assert failed_path.read_bytes() == b"source image"
    assert existing_image.read_bytes() == b"existing image"

    assert file_path.read_bytes() == original_data

    assert repository.recent_for_account(account) == (
        existing_publication,
    )

    for source in sources:
        assert source.read_bytes() == b"source image"

    assert (
        "Could not roll back publication image"
        in caplog.text
    )

    assert "Simulated unexpected rollback failure" not in caplog.text
    assert "RuntimeError" in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

@pytest.mark.parametrize(
    "replacement_type",
    ("regular", "symlink", "hardlink"),
)
def test_repository_preserves_replacement_after_storage_handoff(
    tmp_path,
    monkeypatch,
    replacement_type: str,
) -> None:
    account = Account(
        name="Test account",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    original_store = repository._image_storage.store_owned

    persistence_error = OSError(
        "Simulated persistence failure"
    )

    replaced_paths = []
    displaced_paths = []

    def replacing_store(image):
        stored, identity = original_store(image)

        displaced_path = stored.path.with_name(
            "displaced_" + stored.path.name
        )

        stored.path.rename(displaced_path)

        if replacement_type == "regular":
            stored.path.write_bytes(b"replacement image")
        elif replacement_type == "symlink":
            stored.path.symlink_to(protected)
        else:
            stored.path.hardlink_to(protected)

        replaced_paths.append(stored.path)
        displaced_paths.append(displaced_path)

        return stored, identity

    def failing_write(_data):
        raise persistence_error

    monkeypatch.setattr(
        repository._image_storage,
        "store_owned",
        replacing_store,
    )

    monkeypatch.setattr(
        repository,
        "_write_data",
        failing_write,
    )

    with pytest.raises(OSError) as exc_info:
        repository.add(publication)

    assert exc_info.value is persistence_error

    assert len(replaced_paths) == 1
    assert len(displaced_paths) == 1

    replacement = replaced_paths[0]
    displaced = displaced_paths[0]

    assert set(managed_directory.iterdir()) == {
        replacement,
        displaced,
    }

    if replacement_type == "regular":
        assert replacement.read_bytes() == b"replacement image"
    elif replacement_type == "symlink":
        assert replacement.is_symlink()
        assert replacement.readlink() == protected
    else:
        assert replacement.samefile(protected)

    assert displaced.read_bytes() == b"source image"
    assert source.read_bytes() == b"source image"
    assert protected.read_bytes() == b"protected image"

    assert file_path.read_bytes() == original_data

    assert repository.recent_for_account(account) == (
        existing_publication,
    )

@pytest.mark.parametrize(
    "failure_stage",
    ("serialization", "fsync", "replace"),
)
def test_repository_preserves_persistence_error_when_temp_cleanup_fails(
    tmp_path,
    monkeypatch,
    caplog,
    failure_stage: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    persistence_error = OSError(
        f"Simulated {failure_stage} failure"
    )

    cleanup_error = OSError(
        "Simulated temporary file cleanup failure"
    )

    original_unlink = Path.unlink
    cleanup_attempts = []

    def failing_operation(*_args, **_kwargs):
        raise persistence_error

    def failing_unlink(path, *args, **kwargs):
        if (
            path.parent == tmp_path
            and path.name.startswith(".publications_")
            and path.suffix == ".tmp"
        ):
            cleanup_attempts.append(path)
            raise cleanup_error

        return original_unlink(path, *args, **kwargs)

    operation_by_stage = {
        "serialization": "json.dump",
        "fsync": "os.fsync",
        "replace": "os.replace",
    }

    operation = operation_by_stage[failure_stage]

    monkeypatch.setattr(
        Path,
        "unlink",
        failing_unlink,
    )

    with patch(
        "socialflow.modules.posts.repositories."
        f"json_publication_repository.{operation}",
        side_effect=failing_operation,
    ):
        with pytest.raises(OSError) as exc_info:
            repository.add(publication)

    assert exc_info.value is persistence_error

    assert len(cleanup_attempts) == 1

    temporary_path = cleanup_attempts[0]

    assert temporary_path.is_file()

    assert file_path.read_bytes() == original_data

    assert repository.recent_for_account(account) == (
        existing_publication,
    )

    assert not list(managed_directory.iterdir())

    assert source.read_bytes() == b"source image"

    assert (
        "Could not remove publication temporary file"
        in caplog.text
    )

    assert str(cleanup_error) not in caplog.text
    assert type(cleanup_error).__name__ in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    original_unlink(temporary_path)

def test_repository_skips_temp_cleanup_after_successful_replace(
    tmp_path,
    monkeypatch,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    original_unlink = Path.unlink
    cleanup_attempts = []

    def recording_unlink(path, *args, **kwargs):
        if (
            path.parent == tmp_path
            and path.name.startswith(".publications_")
            and path.suffix == ".tmp"
        ):
            cleanup_attempts.append(path)

        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        recording_unlink,
    )

    repository.add(publication)

    reloaded = JsonPublicationRepository(file_path)
    history = reloaded.recent_for_account(account)

    assert len(history) == 2
    assert history[0].id == publication.id
    assert history[1] == existing_publication

    assert len(history[0].post.images) == 1

    stored_image = history[0].post.images[0]

    assert stored_image.path.parent == managed_directory
    assert stored_image.path.read_bytes() == b"source image"

    assert set(managed_directory.iterdir()) == {
        stored_image.path,
    }

    assert source.read_bytes() == b"source image"

    assert not list(tmp_path.glob(".publications_*.tmp"))

    assert cleanup_attempts == []

@pytest.mark.parametrize(
    "interruption_type",
    (KeyboardInterrupt, SystemExit),
)
@pytest.mark.parametrize(
    "failure_stage",
    ("serialization", "fsync", "replace"),
)
def test_repository_rolls_back_images_on_precommit_interruption(
    tmp_path,
    interruption_type,
    failure_stage: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    sources = tuple(
        tmp_path / f"photo_{index}.png"
        for index in range(2)
    )

    for source in sources:
        source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=tuple(
                ImageAttachment(path=source)
                for source in sources
            ),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    interruption = interruption_type(
        f"Simulated {failure_stage} interruption"
    )

    operation_by_stage = {
        "serialization": "json.dump",
        "fsync": "os.fsync",
        "replace": "os.replace",
    }

    operation = operation_by_stage[failure_stage]

    with patch(
        "socialflow.modules.posts.repositories."
        f"json_publication_repository.{operation}",
        side_effect=interruption,
    ):
        with pytest.raises(interruption_type) as exc_info:
            repository.add(publication)

    assert exc_info.value is interruption

    assert file_path.read_bytes() == original_data

    assert repository.recent_for_account(account) == (
        existing_publication,
    )

    assert not list(tmp_path.glob(".publications_*.tmp"))

    assert set(managed_directory.iterdir()) == {
        existing_image,
    }

    assert existing_image.read_bytes() == b"existing image"

    for source in sources:
        assert source.read_bytes() == b"source image"

@pytest.mark.parametrize(
    "failure_type",
    (KeyboardInterrupt, SystemExit, OSError),
)
def test_repository_preserves_committed_images_after_replace_failure(
    tmp_path,
    failure_type,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    sources = tuple(
        tmp_path / f"photo_{index}.png"
        for index in range(2)
    )

    for source in sources:
        source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=tuple(
                ImageAttachment(path=source)
                for source in sources
            ),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    failure = failure_type(
        "Simulated failure after successful replacement"
    )

    replace_calls = []

    def replacing_then_failing(source_path, destination_path):
        replace_calls.append(
            (source_path, destination_path)
        )

        replace(source_path, destination_path)

        raise failure

    with patch(
        "socialflow.modules.posts.repositories."
        "json_publication_repository.os.replace",
        side_effect=replacing_then_failing,
    ):
        with pytest.raises(failure_type) as exc_info:
            repository.add(publication)

    assert exc_info.value is failure

    assert len(replace_calls) == 1

    assert file_path.read_bytes() != original_data

    reloaded = JsonPublicationRepository(file_path)
    history = reloaded.recent_for_account(account)

    assert len(history) == 2
    assert history[0].id == publication.id
    assert history[1] == existing_publication

    assert len(history[0].post.images) == 2

    stored_paths = {
        image.path
        for image in history[0].post.images
    }

    assert len(stored_paths) == 2

    assert set(managed_directory.iterdir()) == (
        stored_paths | {existing_image}
    )

    for stored_path in stored_paths:
        assert stored_path.read_bytes() == b"source image"

    assert existing_image.read_bytes() == b"existing image"

    for source in sources:
        assert source.read_bytes() == b"source image"

    assert not list(tmp_path.glob(".publications_*.tmp"))

    assert reloaded.missing_images_for_publication(
        publication.id
    ) == ()

@pytest.mark.parametrize(
    "verification_failure",
    (
        "unreadable",
        "invalid_json",
        "invalid_root",
        "invalid_record",
        "missing_id",
        "invalid_id_type",
        "invalid_uuid",
        "verification_keyboard_interrupt",
        "verification_system_exit",
        "verification_runtime_error",
    ),
)
def test_repository_preserves_images_when_commit_state_is_uncertain(
    tmp_path,
    monkeypatch,
    caplog,
    verification_failure: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    persistence_error = OSError(
        "Simulated persistence failure"
    )

    verification_error = PermissionError(
        "Simulated commit verification failure"
    )

    from socialflow.infrastructure.storage.private_storage import (
        read_private_text,
    )

    original_read = read_private_text
    verification_started = False
    verification_attempts = []

    invalid_content = {
        "invalid_json": "{invalid",
        "invalid_root": "{}",
        "invalid_record": "[null]",
        "missing_id": "[{}]",
        "invalid_id_type": '[{"id": 123}]',
        "invalid_uuid": '[{"id": "invalid-uuid"}]',
    }

    verification_errors = {
        "unreadable": verification_error,
        "verification_keyboard_interrupt": KeyboardInterrupt(
            "Simulated verification interruption"
        ),
        "verification_system_exit": SystemExit(
            "Simulated verification exit"
        ),
        "verification_runtime_error": RuntimeError(
            "Simulated unexpected verification failure"
        ),
    }

    def controlled_read(path):
        if path == file_path and verification_started:
            verification_attempts.append(path)

            if verification_failure in verification_errors:
                raise verification_errors[verification_failure]

        return original_read(path)

    def failing_write(_data):
        nonlocal verification_started

        if verification_failure in invalid_content:
            file_path.write_text(
                invalid_content[verification_failure],
                encoding="utf-8",
            )

        verification_started = True

        raise persistence_error

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "json_publication_repository.read_private_text",
        controlled_read,
    )

    monkeypatch.setattr(
        repository,
        "_write_data",
        failing_write,
    )

    with pytest.raises(OSError) as exc_info:
        repository.add(publication)

    assert exc_info.value is persistence_error

    assert verification_attempts == [file_path]

    verification_started = False

    managed_paths = set(managed_directory.iterdir())

    assert len(managed_paths) == 2
    assert existing_image in managed_paths

    stored_path = next(
        iter(managed_paths - {existing_image})
    )

    assert stored_path.read_bytes() == b"source image"
    assert existing_image.read_bytes() == b"existing image"
    assert source.read_bytes() == b"source image"

    if verification_failure in verification_errors:
        assert file_path.read_bytes() == original_data
    else:
        assert file_path.read_text(
            encoding="utf-8"
        ) == invalid_content[verification_failure]

    assert (
        "Could not verify publication persistence state"
        in caplog.text
    )

    assert not list(tmp_path.glob(".publications_*.tmp"))

@pytest.mark.parametrize(
    "identity_format",
    (
        "canonical",
        "uppercase",
        "hex",
        "braced",
        "urn",
        "duplicate",
        "normalized_duplicate",
        "unrelated",
    ),
)
def test_repository_verifies_normalized_commit_identity(
    tmp_path,
    caplog,
    identity_format: str,
) -> None:
    file_path = tmp_path / "publications.json"

    repository = JsonPublicationRepository(file_path)

    publication_id = PublicationId(
        value=UUID("abcdef12-3456-7890-abcd-ef1234567890")
    )

    unrelated_id = UUID(
        "fedcba98-7654-3210-fedc-ba9876543210"
    )

    canonical_id = str(publication_id.value)

    records_by_format = {
        "canonical": [
            {"id": canonical_id},
        ],
        "uppercase": [
            {"id": canonical_id.upper()},
        ],
        "hex": [
            {"id": publication_id.value.hex},
        ],
        "braced": [
            {"id": "{" + canonical_id + "}"},
        ],
        "urn": [
            {"id": publication_id.value.urn},
        ],
        "duplicate": [
            {"id": str(unrelated_id)},
            {"id": str(unrelated_id)},
        ],
        "normalized_duplicate": [
            {"id": str(unrelated_id)},
            {"id": unrelated_id.hex.upper()},
        ],
        "unrelated": [
            {"id": str(unrelated_id)},
        ],
    }

    file_path.write_text(
        json.dumps(records_by_format[identity_format]),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    can_roll_back = repository._can_roll_back_publication(
        publication_id
    )

    assert can_roll_back is (
        identity_format == "unrelated"
    )

    assert file_path.read_bytes() == original_data

    if identity_format in (
        "duplicate",
        "normalized_duplicate",
    ):
        assert (
            "Could not verify publication persistence state"
            in caplog.text
        )

        assert "Duplicate publication ID." not in caplog.text
        assert "ValueError" in caplog.text
        assert "Traceback" not in caplog.text
    else:
        assert (
            "Could not verify publication persistence state"
            not in caplog.text
        )

    assert not list(tmp_path.glob(".publications_*.tmp"))

@pytest.mark.parametrize(
    "interruption_type",
    (KeyboardInterrupt, SystemExit),
)
@pytest.mark.parametrize(
    "failed_rollback_index",
    (0, 1, 2),
)
def test_repository_isolates_secondary_rollback_interruption(
    tmp_path,
    monkeypatch,
    caplog,
    interruption_type,
    failed_rollback_index: int,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    sources = tuple(
        tmp_path / f"photo_{index}.png"
        for index in range(3)
    )

    for source in sources:
        source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=tuple(
                ImageAttachment(path=source)
                for source in sources
            ),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    persistence_error = OSError(
        "Simulated persistence failure"
    )

    interruption = interruption_type(
        "Simulated secondary rollback interruption"
    )

    original_rollback = repository._image_storage.rollback
    rollback_attempts = []

    def interrupted_rollback(image, identity):
        rollback_index = len(rollback_attempts)

        rollback_attempts.append(image.path)

        if rollback_index == failed_rollback_index:
            raise interruption

        original_rollback(image, identity)

    def failing_write(_data):
        raise persistence_error

    monkeypatch.setattr(
        repository._image_storage,
        "rollback",
        interrupted_rollback,
    )

    monkeypatch.setattr(
        repository,
        "_write_data",
        failing_write,
    )

    with pytest.raises(BaseException) as exc_info:
        repository.add(publication)

    assert exc_info.value is persistence_error

    assert len(rollback_attempts) == 3
    assert len(set(rollback_attempts)) == 3

    retained_image = rollback_attempts[
        failed_rollback_index
    ]

    assert set(managed_directory.iterdir()) == {
        existing_image,
        retained_image,
    }

    assert retained_image.read_bytes() == b"source image"
    assert existing_image.read_bytes() == b"existing image"

    for source in sources:
        assert source.read_bytes() == b"source image"

    assert file_path.read_bytes() == original_data

    assert repository.recent_for_account(account) == (
        existing_publication,
    )

    assert (
        "Could not roll back publication image"
        in caplog.text
    )

    assert str(interruption) not in caplog.text
    assert type(interruption).__name__ in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert not list(tmp_path.glob(".publications_*.tmp"))

@pytest.mark.parametrize(
    "cleanup_error_type",
    (KeyboardInterrupt, SystemExit, RuntimeError),
)
@pytest.mark.parametrize(
    "failure_stage",
    ("serialization", "fsync", "replace"),
)
def test_repository_preserves_error_on_secondary_temp_cleanup_failure(
    tmp_path,
    monkeypatch,
    caplog,
    cleanup_error_type,
    failure_stage: str,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    existing_publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(existing_publication)

    original_data = file_path.read_bytes()

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    publication = Publication(
        id=PublicationId(value=UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(ImageAttachment(path=source),),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    persistence_error = OSError(
        "Simulated persistence failure"
    )

    cleanup_error = cleanup_error_type(
        "Simulated secondary temporary cleanup failure"
    )

    original_unlink = Path.unlink
    cleanup_attempts = []

    def failing_unlink(path, *args, **kwargs):
        if (
            path.parent == tmp_path
            and path.name.startswith(".publications_")
            and path.suffix == ".tmp"
        ):
            cleanup_attempts.append(path)

            raise cleanup_error

        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        failing_unlink,
    )

    module_path = (
        "socialflow.modules.posts.repositories."
        "json_publication_repository"
    )

    failure_targets = {
        "serialization": f"{module_path}.json.dump",
        "fsync": f"{module_path}.os.fsync",
        "replace": f"{module_path}.os.replace",
    }

    try:
        with patch(
            failure_targets[failure_stage],
            side_effect=persistence_error,
        ):
            with pytest.raises(BaseException) as exc_info:
                repository.add(publication)

        assert exc_info.value is persistence_error

        assert len(cleanup_attempts) == 1

        temporary_path = cleanup_attempts[0]

        assert temporary_path.is_file()

        assert list(
            tmp_path.glob(".publications_*.tmp")
        ) == [temporary_path]

        assert file_path.read_bytes() == original_data

        assert repository.recent_for_account(account) == (
            existing_publication,
        )

        assert not list(managed_directory.iterdir())

        assert source.read_bytes() == b"source image"

        assert (
            "Could not remove publication temporary file"
            in caplog.text
        )

        assert str(cleanup_error) not in caplog.text
        assert type(cleanup_error).__name__ in caplog.text
        assert str(tmp_path) not in caplog.text
        assert "Traceback" not in caplog.text

    finally:
        for temporary_path in cleanup_attempts:
            original_unlink(
                temporary_path,
                missing_ok=True,
            )

@pytest.mark.parametrize(
    "invalid_content",
    (
        "{}",
        '""',
        "null",
        "123",
        "true",
        '{"publications": []}',
        "[null]",
        "[123]",
        '["invalid record"]',
        "[[]]",
    ),
)
def test_repository_rejects_invalid_history_structure(
    tmp_path,
    invalid_content: str,
) -> None:
    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    file_path.write_text(
        invalid_content,
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    repository = JsonPublicationRepository(file_path)

    with pytest.raises(ValueError):
        repository.migrate_legacy_records()

    assert file_path.read_bytes() == original_data

    assert not managed_directory.exists()

    assert not list(
        tmp_path.glob(".publications_*.tmp")
    )

def test_repository_accepts_empty_history_list(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"

    file_path.write_text(
        "[]",
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    repository.migrate_legacy_records()

    assert repository.recent_for_account(account) == ()

    assert file_path.read_bytes() == original_data

    assert not (
        tmp_path / "publication_images"
    ).exists()

    assert not list(
        tmp_path.glob(".publications_*.tmp")
    )

@pytest.mark.parametrize(
    "invalid_field",
    (
        "missing_account",
        "null_account",
        "invalid_account",
        "missing_post",
        "null_post",
        "invalid_post",
        "missing_published_at",
        "null_published_at",
        "invalid_published_at",
        "null_publication_id",
        "invalid_publication_id_type",
        "invalid_publication_id",
    ),
)
def test_repository_rejects_malformed_publication_record(
    tmp_path,
    invalid_field: str,
) -> None:
    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(publication)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    record = records[0]

    if invalid_field == "missing_account":
        del record["account"]

    elif invalid_field == "null_account":
        record["account"] = None

    elif invalid_field == "invalid_account":
        record["account"] = []

    elif invalid_field == "missing_post":
        del record["post"]

    elif invalid_field == "null_post":
        record["post"] = None

    elif invalid_field == "invalid_post":
        record["post"] = []

    elif invalid_field == "missing_published_at":
        del record["published_at"]

    elif invalid_field == "null_published_at":
        record["published_at"] = None

    elif invalid_field == "invalid_published_at":
        record["published_at"] = "invalid-datetime"

    elif invalid_field == "null_publication_id":
        record["id"] = None

    elif invalid_field == "invalid_publication_id_type":
        record["id"] = 123

    elif invalid_field == "invalid_publication_id":
        record["id"] = "invalid-uuid"

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    with pytest.raises(ValueError):
        repository.migrate_legacy_records()

    assert file_path.read_bytes() == original_data

    assert set(managed_directory.iterdir()) == {
        existing_image,
    }

    assert existing_image.read_bytes() == b"existing image"

    assert not list(
        tmp_path.glob(".publications_*.tmp")
    )

@pytest.mark.parametrize(
    ("section", "field", "invalid_value"),
    (
        ("account", "name", None),
        ("account", "name", 123),
        ("account", "destination", None),
        ("account", "destination", "invalid-destination"),
        ("account", "id", 123),
        ("account", "id", "invalid-uuid"),
        ("post", "text", None),
        ("post", "text", 123),
        ("post", "language", None),
        ("post", "language", "invalid-language"),
        ("post", "title", None),
        ("post", "title", 123),
        ("post", "title", []),
        ("post", "title", {}),
        ("post", "category_ids", None),
        ("post", "category_ids", 123),
        ("post", "category_ids", "123"),
        ("post", "category_ids", {}),
        ("post", "category_ids", ["123"]),
        ("post", "category_ids", [None]),
        ("post", "category_ids", [True]),
        ("post", "category_ids", [1.5]),
        ("post", "category_ids", [12, "34"]),
        ("post", "tags", None),
        ("post", "tags", "invalid-tags"),
        ("post", "tags", {}),
        ("post", "tags", [123]),
        ("post", "images", None),
        ("post", "images", "invalid-images"),
        ("post", "images", {}),
        ("post", "images", [123]),
    ),
)
def test_repository_rejects_invalid_nested_publication_data(
    tmp_path,
    section: str,
    field: str,
    invalid_value,
) -> None:
    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(publication)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    records[0][section][field] = invalid_value

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    managed_directory.mkdir(exist_ok=True)

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    with pytest.raises(ValueError):
        repository.migrate_legacy_records()

    assert file_path.read_bytes() == original_data

    assert set(managed_directory.iterdir()) == {
        existing_image,
    }

    assert existing_image.read_bytes() == b"existing image"

    assert not list(
        tmp_path.glob(".publications_*.tmp")
    )

@pytest.mark.parametrize(
    ("section", "field"),
    (
        ("account", "name"),
        ("account", "destination"),
        ("post", "text"),
        ("post", "language"),
    ),
)
def test_repository_rejects_missing_nested_publication_fields(
    tmp_path,
    section: str,
    field: str,
) -> None:
    file_path = tmp_path / "publications.json"

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account=account,
        text="Existing publication",
        published_at=datetime(2026, 10, 5, 12, 0),
    )

    repository.add(publication)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    del records[0][section][field]

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    with pytest.raises(ValueError):
        repository.migrate_legacy_records()

    assert file_path.read_bytes() == original_data

    assert not (
        tmp_path / "publication_images"
    ).exists()

    assert not list(
        tmp_path.glob(".publications_*.tmp")
    )

@pytest.mark.parametrize(
    "operation",
    (
        "migration",
        "recent",
        "missing_images",
        "add",
    ),
)
@pytest.mark.parametrize(
    "invalid_content",
    (
        "{invalid",
        "{}",
        "[null]",
        '[{"account": null}]',
        '[{"account": {}, "post": {}}]',
    ),
)
def test_repository_preserves_corrupted_history_across_operations(
    tmp_path,
    operation: str,
    invalid_content: str,
) -> None:
    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    managed_directory.mkdir()

    existing_image = managed_directory / "existing.png"
    existing_image.write_bytes(b"existing image")

    source_image = tmp_path / "source.png"
    source_image.write_bytes(b"source image")

    file_path.write_text(
        invalid_content,
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = Publication(
        id=PublicationId(UUID(int=2)),
        account=account,
        post=Post(
            text="New publication",
            language=Language.ENGLISH,
            images=(
                ImageAttachment(path=source_image),
            ),
        ),
        published_at=datetime(2026, 10, 5, 13, 0),
    )

    with pytest.raises(ValueError):
        if operation == "migration":
            repository.migrate_legacy_records()

        elif operation == "recent":
            repository.recent_for_account(account)

        elif operation == "missing_images":
            repository.missing_images_for_publication(
                publication.id
            )

        elif operation == "add":
            repository.add(publication)

    assert file_path.read_bytes() == original_data

    assert set(managed_directory.iterdir()) == {
        existing_image,
    }

    assert existing_image.read_bytes() == b"existing image"

    assert source_image.read_bytes() == b"source image"

    assert not list(
        tmp_path.glob(".publications_*.tmp")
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

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_publication_repository_creates_private_storage(
    tmp_path,
) -> None:
    directory = tmp_path / "socialflow"
    file_path = directory / "publications.json"
    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Private Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account,
        "Private publication",
        datetime(2026, 12, 9, 12, 0),
    )

    previous_umask = os.umask(0o022)

    try:
        repository.add(publication)
    finally:
        os.umask(previous_umask)

    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o600
    assert repository.recent_for_account(account) == (
        publication,
    )


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_publication_repository_secures_existing_file(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"
    file_path.write_text("[]", encoding="utf-8")
    file_path.chmod(0o644)

    repository = JsonPublicationRepository(file_path)

    repository.migrate_legacy_records()

    assert stat.S_IMODE(file_path.stat().st_mode) == 0o600
    assert file_path.read_text(encoding="utf-8") == "[]"


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
@pytest.mark.parametrize("operation", ["read", "write"])
def test_publication_repository_rejects_unsafe_file(
    tmp_path,
    link_type,
    operation,
) -> None:
    external_file = tmp_path / "external.json"
    external_file.write_text("[]", encoding="utf-8")
    external_file.chmod(0o644)

    file_path = tmp_path / "publications.json"

    if link_type == "symlink":
        file_path.symlink_to(external_file)
    else:
        os.link(external_file, file_path)

    repository = JsonPublicationRepository(file_path)

    with pytest.raises(OSError):
        if operation == "read":
            repository.migrate_legacy_records()
        else:
            repository._write_data([])

    assert file_path.exists()
    assert external_file.read_text(encoding="utf-8") == "[]"
    assert stat.S_IMODE(external_file.stat().st_mode) == 0o644
    assert sorted(tmp_path.iterdir()) == [
        external_file,
        file_path,
    ]


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("operation", ["read", "write"])
def test_publication_repository_rejects_dangling_symlink(
    tmp_path,
    operation,
) -> None:
    target = tmp_path / "missing.json"
    file_path = tmp_path / "publications.json"
    file_path.symlink_to(target)

    repository = JsonPublicationRepository(file_path)

    with pytest.raises(OSError) as error:
        if operation == "read":
            repository.migrate_legacy_records()
        else:
            repository._write_data([])

    assert not isinstance(error.value, FileNotFoundError)
    assert file_path.is_symlink()
    assert not target.exists()


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("operation", ["read", "write"])
def test_publication_repository_rejects_symlink_directory(
    tmp_path,
    operation,
) -> None:
    external_directory = tmp_path / "external"
    external_directory.mkdir()
    external_directory.chmod(0o755)

    external_file = external_directory / "publications.json"
    external_file.write_text("[]", encoding="utf-8")
    external_file.chmod(0o644)

    directory = tmp_path / "socialflow"
    directory.symlink_to(
        external_directory,
        target_is_directory=True,
    )

    repository = JsonPublicationRepository(
        directory / "publications.json"
    )

    with pytest.raises(OSError):
        if operation == "read":
            repository.migrate_legacy_records()
        else:
            repository._write_data([])

    assert directory.is_symlink()
    assert external_file.read_text(encoding="utf-8") == "[]"
    assert stat.S_IMODE(external_file.stat().st_mode) == 0o644
    assert stat.S_IMODE(
        external_directory.stat().st_mode
    ) == 0o755

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize(
    "operation",
    ["migration", "history", "missing_images", "rollback", "write"],
)
def test_publication_repository_rejects_fifo(
    tmp_path,
    operation,
) -> None:
    file_path = tmp_path / "publications.json"
    os.mkfifo(file_path, 0o600)

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Private Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account,
        "Private publication",
        datetime(2026, 12, 9, 12, 0),
    )

    if operation == "rollback":
        assert repository._can_roll_back_publication(
            publication.id
        ) is False
    else:
        with pytest.raises(OSError):
            if operation == "migration":
                repository.migrate_legacy_records()
            elif operation == "history":
                repository.recent_for_account(account)
            elif operation == "missing_images":
                repository.missing_images_for_publication(
                    publication.id
                )
            else:
                repository._write_data([])

    assert stat.S_ISFIFO(file_path.lstat().st_mode)
    assert stat.S_IMODE(file_path.lstat().st_mode) == 0o600
    assert list(tmp_path.iterdir()) == [file_path]


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize(
    "link_type",
    ["symlink", "hardlink", "dangling_symlink"],
)
@pytest.mark.parametrize(
    "operation",
    ["add", "history", "missing_images", "rollback"],
)
def test_publication_repository_rejects_unsafe_read_paths(
    tmp_path,
    link_type,
    operation,
) -> None:
    external_file = tmp_path / "external.json"
    file_path = tmp_path / "publications.json"

    if link_type != "dangling_symlink":
        external_file.write_text("[]", encoding="utf-8")
        external_file.chmod(0o644)

    if link_type == "hardlink":
        os.link(external_file, file_path)
    else:
        file_path.symlink_to(external_file)

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Private Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(
        account,
        "Private publication",
        datetime(2026, 12, 9, 12, 0),
    )

    if operation == "rollback":
        assert repository._can_roll_back_publication(
            publication.id
        ) is False
    else:
        with pytest.raises(OSError) as error:
            if operation == "add":
                repository.add(publication)
            elif operation == "history":
                repository.recent_for_account(account)
            else:
                repository.missing_images_for_publication(
                    publication.id
                )

        assert not isinstance(
            error.value,
            FileNotFoundError,
        )

    if link_type == "dangling_symlink":
        assert file_path.is_symlink()
        assert not external_file.exists()
        assert list(tmp_path.iterdir()) == [file_path]
    else:
        assert file_path.exists()
        assert external_file.read_text(
            encoding="utf-8"
        ) == "[]"
        assert stat.S_IMODE(
            external_file.stat().st_mode
        ) == 0o644
        assert sorted(tmp_path.iterdir()) == [
            external_file,
            file_path,
        ]

    if link_type == "hardlink":
        assert file_path.stat().st_ino == (
            external_file.stat().st_ino
        )
    else:
        assert file_path.is_symlink()