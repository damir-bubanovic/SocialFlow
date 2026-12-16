"""JSON publication repository atomicity tests."""

import json
from datetime import (
    datetime,
)
from uuid import UUID
import pytest
from unittest.mock import patch
from pathlib import Path
from os import replace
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
