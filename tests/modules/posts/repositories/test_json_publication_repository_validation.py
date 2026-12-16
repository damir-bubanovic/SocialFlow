"""JSON publication repository validation tests."""

import json
from datetime import datetime, timedelta
from uuid import UUID
import pytest
from unittest.mock import patch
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
