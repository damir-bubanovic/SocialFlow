import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from threading import Barrier
from uuid import UUID

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.posts.models.language import Language
from socialflow.modules.posts.models.post import Post
from socialflow.modules.posts.models.publication import Publication
from socialflow.modules.posts.models.publication_id import PublicationId
from socialflow.modules.posts.repositories.publication_repository import (
    PublicationRepository,
)
from socialflow.modules.posts.repositories.in_memory_publication_repository import (
    InMemoryPublicationRepository,
)
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)
from socialflow.modules.accounts.models.account_id import AccountId


def test_publication_repository_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        PublicationRepository()


@pytest.fixture(params=("memory", "json"))
def repository(request, tmp_path) -> PublicationRepository:
    if request.param == "memory":
        return InMemoryPublicationRepository()

    return JsonPublicationRepository(
        tmp_path / "publications.json"
    )


def create_publication(account: Account) -> Publication:
    return Publication(
        id=PublicationId(
            UUID("11111111-1111-1111-1111-111111111111")
        ),
        account=account,
        post=Post(
            text="Original publication",
            language=Language.ENGLISH,
        ),
        published_at=datetime(2026, 10, 5, 21, 30),
    )


def test_repository_preserves_history_after_account_rename(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(account)
    repository.add(publication)

    renamed_account = replace(
        account,
        name="Renamed Facebook",
    )

    assert renamed_account.id == account.id

    assert repository.recent_for_account(
        renamed_account
    ) == (publication,)


def test_repository_isolates_accounts_with_identical_names(
    repository: PublicationRepository,
) -> None:
    original_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    unrelated_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    assert original_account.id != unrelated_account.id

    publication = create_publication(original_account)
    repository.add(publication)

    assert repository.recent_for_account(
        original_account
    ) == (publication,)

    assert repository.recent_for_account(
        unrelated_account
    ) == ()

@pytest.mark.parametrize(
    "different_field",
    ("name", "destination"),
)
def test_repository_isolates_unresolved_legacy_accounts(
    repository: PublicationRepository,
    different_field: str,
) -> None:
    legacy_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
        id=AccountId(UUID(int=0)),
    )

    if different_field == "name":
        unrelated_account = replace(
            legacy_account,
            name="Other Facebook",
        )
    else:
        unrelated_account = replace(
            legacy_account,
            destination=PublishingDestination.WORDPRESS,
        )

    publication = create_publication(legacy_account)
    repository.add(publication)

    assert repository.recent_for_account(
        legacy_account
    ) == (publication,)

    assert repository.recent_for_account(
        unrelated_account
    ) == ()

@pytest.mark.parametrize(
    "stored_is_legacy",
    (True, False),
)
def test_repository_isolates_legacy_and_identified_accounts(
    repository: PublicationRepository,
    stored_is_legacy: bool,
) -> None:
    identified_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    legacy_account = replace(
        identified_account,
        id=AccountId(UUID(int=0)),
    )

    if stored_is_legacy:
        stored_account = legacy_account
        unrelated_account = identified_account
    else:
        stored_account = identified_account
        unrelated_account = legacy_account

    publication = create_publication(stored_account)
    repository.add(publication)

    assert repository.recent_for_account(
        stored_account
    ) == (publication,)

    assert repository.recent_for_account(
        unrelated_account
    ) == ()

@pytest.mark.parametrize("limit", (-1, -5))
def test_repository_rejects_negative_history_limit(
    repository: PublicationRepository,
    limit: int,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    repository.add(create_publication(account))

    with pytest.raises(ValueError, match="limit"):
        repository.recent_for_account(
            account,
            limit=limit,
        )


def test_repository_accepts_zero_history_limit(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(account)
    repository.add(publication)

    assert repository.recent_for_account(
        account,
        limit=0,
    ) == ()

    assert repository.recent_for_account(
        account
    ) == (publication,)


def test_repository_rejects_negative_limit_when_empty(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    with pytest.raises(ValueError, match="limit"):
        repository.recent_for_account(
            account,
            limit=-1,
        )

def test_repository_preserves_concurrent_publications(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    worker_count = 8
    barrier = Barrier(worker_count)

    publications = tuple(
        replace(
            create_publication(account),
            id=PublicationId(UUID(int=index + 1)),
        )
        for index in range(worker_count)
    )

    def store(publication: Publication) -> None:
        barrier.wait(timeout=5)
        repository.add(publication)

    with ThreadPoolExecutor(
        max_workers=worker_count,
    ) as executor:
        futures = [
            executor.submit(store, publication)
            for publication in publications
        ]

        for future in futures:
            future.result(timeout=10)

    history = repository.recent_for_account(
        account,
        limit=worker_count,
    )

    assert len(history) == worker_count
    assert {publication.id for publication in history} == {
        publication.id for publication in publications
    }


def test_repository_rejects_concurrent_duplicate_ids(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(account)

    worker_count = 8
    barrier = Barrier(worker_count)

    def store() -> bool:
        barrier.wait(timeout=5)

        try:
            repository.add(publication)
        except ValueError as error:
            assert str(error) == "Duplicate publication ID."
            return False

        return True

    with ThreadPoolExecutor(
        max_workers=worker_count,
    ) as executor:
        futures = [
            executor.submit(store)
            for _ in range(worker_count)
        ]

        results = [
            future.result(timeout=10)
            for future in futures
        ]

    assert results.count(True) == 1
    assert results.count(False) == worker_count - 1

    assert repository.recent_for_account(
        account
    ) == (publication,)

def test_repository_preserves_history_during_concurrent_writes(
    repository: PublicationRepository,
) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    initial = create_publication(account)
    repository.add(initial)

    worker_count = 8
    barrier = Barrier(worker_count + 1)

    publications = tuple(
        replace(
            initial,
            id=PublicationId(UUID(int=index + 1)),
        )
        for index in range(worker_count)
    )

    def store(publication: Publication) -> None:
        barrier.wait(timeout=5)
        repository.add(publication)

    def read_history() -> None:
        barrier.wait(timeout=5)

        previous_ids = {initial.id}

        for _ in range(20):
            current_history = repository.recent_for_account(
                account,
                limit=worker_count + 1,
            )

            current_ids = {
                publication.id
                for publication in current_history
            }

            assert previous_ids <= current_ids
            assert len(current_ids) == len(current_history)

            previous_ids = current_ids

    with ThreadPoolExecutor(
        max_workers=worker_count + 1,
    ) as executor:
        reader = executor.submit(read_history)

        writers = [
            executor.submit(store, publication)
            for publication in publications
        ]

        for writer in writers:
            writer.result(timeout=10)

        reader.result(timeout=10)

    history = repository.recent_for_account(
        account,
        limit=worker_count + 1,
    )

    assert len(history) == worker_count + 1

def test_json_repository_preserves_concurrent_migration_and_insertion(
    tmp_path,
) -> None:
    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(account)
    repository.add(original)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    del records[0]["id"]

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    new_publication = replace(
        original,
        id=PublicationId(UUID(int=2)),
    )

    barrier = Barrier(4)

    def migrate() -> None:
        barrier.wait(timeout=5)
        repository.migrate_legacy_records()

    def store() -> None:
        barrier.wait(timeout=5)
        repository.add(new_publication)

    def read_history() -> None:
        barrier.wait(timeout=5)
        repository.recent_for_account(account)

    def inspect_images() -> None:
        barrier.wait(timeout=5)
        repository.missing_images_for_publication(
            original.id
        )

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(migrate),
            executor.submit(store),
            executor.submit(read_history),
            executor.submit(inspect_images),
        ]

        for future in futures:
            future.result(timeout=10)

    history = repository.recent_for_account(account)

    assert len(history) == 2

    publication_ids = {
        publication.id
        for publication in history
    }

    assert len(publication_ids) == 2
    assert new_publication.id in publication_ids
    assert original.id not in publication_ids

    persisted_records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    assert len(persisted_records) == 2

    assert {
        record["id"]
        for record in persisted_records
    } == {
        str(publication_id)
        for publication_id in publication_ids
    }

    assert repository.recent_for_account(account) == history

@pytest.mark.parametrize(
    "operation",
    (
        "history",
        "add",
        "migration",
        "missing_images",
    ),
)
def test_json_repository_rejects_existing_duplicate_ids(
    tmp_path,
    operation: str,
) -> None:
    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    publication = create_publication(account)
    repository.add(publication)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    records.append(records[0].copy())

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    new_publication = replace(
        publication,
        id=PublicationId(UUID(int=2)),
    )

    with pytest.raises(
        ValueError,
        match="Duplicate publication ID",
    ):
        if operation == "history":
            repository.recent_for_account(account)
        elif operation == "add":
            repository.add(new_publication)
        elif operation == "migration":
            repository.migrate_legacy_records()
        else:
            repository.missing_images_for_publication(
                publication.id
            )

    assert file_path.read_bytes() == original_data

@pytest.mark.parametrize(
    "collision_type",
    ("existing_id", "generated_id"),
)
def test_json_repository_preserves_data_on_migration_id_collision(
    tmp_path,
    monkeypatch,
    collision_type: str,
) -> None:
    file_path = tmp_path / "publications.json"
    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(account)

    second = replace(
        original,
        id=PublicationId(UUID(int=2)),
    )

    repository.add(original)
    repository.add(second)

    records = json.loads(
        file_path.read_text(encoding="utf-8")
    )

    del records[1]["id"]

    if collision_type == "generated_id":
        del records[0]["id"]

    file_path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )

    original_data = file_path.read_bytes()

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "json_publication_repository.uuid4",
        lambda: original.id.value,
    )

    with pytest.raises(
        ValueError,
        match="Duplicate publication ID",
    ):
        repository.migrate_legacy_records()

    assert file_path.read_bytes() == original_data

    assert not tuple(
        tmp_path.glob(".publications_*.tmp")
    )

@pytest.mark.parametrize(
    "replacement_type",
    ("regular", "symlink", "hardlink"),
)
def test_json_repository_preserves_replaced_image_on_rollback(
    tmp_path,
    monkeypatch,
    replacement_type: str,
) -> None:
    from socialflow.modules.posts.models.image_attachment import (
        ImageAttachment,
    )

    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    file_path = tmp_path / "publications.json"
    managed_directory = tmp_path / "publication_images"

    repository = JsonPublicationRepository(file_path)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    original = create_publication(account)

    repository.add(original)

    original_data = file_path.read_bytes()

    publication = replace(
        original,
        id=PublicationId(UUID(int=2)),
        post=replace(
            original.post,
            images=(ImageAttachment(path=source),),
        ),
    )

    persistence_error = OSError("Simulated persistence failure")
    replaced_paths = []

    def failing_write(data):
        stored_path = next(managed_directory.iterdir())

        assert stored_path.read_bytes() == b"source image"
        assert data[-1]["post"]["images"] == [str(stored_path)]

        displaced_path = stored_path.with_name(
            "displaced_" + stored_path.name
        )

        stored_path.rename(displaced_path)

        if replacement_type == "regular":
            stored_path.write_bytes(b"replacement image")
        elif replacement_type == "symlink":
            stored_path.symlink_to(protected)
        else:
            stored_path.hardlink_to(protected)

        replaced_paths.append(stored_path)

        raise persistence_error

    monkeypatch.setattr(
        repository,
        "_write_data",
        failing_write,
    )

    with pytest.raises(OSError) as exc_info:
        repository.add(publication)

    assert exc_info.value is persistence_error
    assert file_path.read_bytes() == original_data

    assert len(replaced_paths) == 1

    replacement = replaced_paths[0]

    assert replacement.is_file()

    if replacement_type == "regular":
        assert replacement.read_bytes() == b"replacement image"
    elif replacement_type == "symlink":
        assert replacement.is_symlink()
        assert replacement.readlink() == protected
    else:
        assert replacement.samefile(protected)

    assert source.read_bytes() == b"source image"
    assert protected.read_bytes() == b"protected image"

    assert repository.recent_for_account(account) == (original,)