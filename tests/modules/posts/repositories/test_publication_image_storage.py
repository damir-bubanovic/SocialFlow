import pytest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import UUID

from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.repositories.publication_image_storage import (
    PublicationImageStorage,
)


def test_store_creates_managed_image_copy(tmp_path) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"image content")

    storage = PublicationImageStorage(tmp_path / "managed")
    stored = storage.store(ImageAttachment(path=source))

    assert stored.path.is_file()
    assert stored.path.read_bytes() == b"image content"
    assert stored.path != source
    assert source.is_file()


def test_store_avoids_filename_collisions(tmp_path) -> None:
    source = tmp_path / "photo.jpg"
    source.write_bytes(b"image content")

    storage = PublicationImageStorage(tmp_path / "managed")
    attachment = ImageAttachment(path=source)

    first = storage.store(attachment)
    second = storage.store(attachment)

    assert first.path != second.path
    assert first.path.is_file()
    assert second.path.is_file()


def test_store_rejects_missing_source(tmp_path) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"image content")

    attachment = ImageAttachment(path=source)
    source.unlink()

    storage = PublicationImageStorage(tmp_path / "managed")

    with pytest.raises(FileNotFoundError):
        storage.store(attachment)

def test_store_removes_partial_file_when_copy_fails(
    tmp_path,
) -> None:
    source = tmp_path / "original.png"
    source.write_bytes(b"image content")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    attachment = ImageAttachment(path=source)

    def failing_copy(_source_path, destination_path):
        destination_path.write_bytes(b"partial content")
        raise OSError("Simulated copy failure")

    with patch(
        "socialflow.modules.posts.repositories.publication_image_storage.shutil.copy2",
        side_effect=failing_copy,
    ):
        with pytest.raises(OSError, match="Simulated copy failure"):
            storage.store(attachment)

    assert not list(managed_directory.glob("*"))
    assert source.is_file()

@pytest.mark.parametrize(
    "destination_type",
    ("regular", "symlink", "hardlink"),
)
def test_store_preserves_existing_destination_on_collision(
    tmp_path,
    monkeypatch,
    destination_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"new image content")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image content")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    fixed_uuid = UUID(int=1)

    existing = managed_directory / (
        f"{fixed_uuid.hex}_{source.name}"
    )

    if destination_type == "regular":
        existing.write_bytes(b"protected image content")
    elif destination_type == "symlink":
        existing.symlink_to(protected)
    else:
        existing.hardlink_to(protected)

    original_stat = existing.lstat()

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.uuid4",
        lambda: fixed_uuid,
    )

    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(
        ImageAttachment(path=source)
    )

    assert stored.path != existing
    assert stored.path.parent == managed_directory
    assert stored.path.read_bytes() == b"new image content"
    assert not stored.path.is_symlink()

    assert existing.read_bytes() == b"protected image content"
    assert existing.lstat().st_ino == original_stat.st_ino
    assert protected.read_bytes() == b"protected image content"
    assert source.read_bytes() == b"new image content"

    assert not stored.path.samefile(existing)
    assert not stored.path.samefile(source)
    assert not stored.path.samefile(protected)

    if destination_type == "symlink":
        assert existing.is_symlink()
        assert existing.readlink() == protected
    elif destination_type == "hardlink":
        assert existing.samefile(protected)

    assert set(managed_directory.iterdir()) == {
        existing,
        stored.path,
    }

def test_store_preserves_concurrent_copies_with_identical_uuid(
    tmp_path,
    monkeypatch,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"image content")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)
    attachment = ImageAttachment(path=source)

    fixed_uuid = UUID(int=1)

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.uuid4",
        lambda: fixed_uuid,
    )

    worker_count = 8
    barrier = Barrier(worker_count)

    def store_image() -> ImageAttachment:
        barrier.wait(timeout=10)
        return storage.store(attachment)

    with ThreadPoolExecutor(
        max_workers=worker_count,
    ) as executor:
        futures = [
            executor.submit(store_image)
            for _ in range(worker_count)
        ]

        stored_images = tuple(
            future.result(timeout=10)
            for future in futures
        )

    stored_paths = {
        image.path
        for image in stored_images
    }

    assert len(stored_paths) == worker_count
    assert set(managed_directory.iterdir()) == stored_paths

    for stored_path in stored_paths:
        assert stored_path.read_bytes() == b"image content"
        assert not stored_path.is_symlink()
        assert not stored_path.samefile(source)

    assert len({
        path.stat().st_ino
        for path in stored_paths
    }) == worker_count

    assert source.read_bytes() == b"image content"

@pytest.mark.parametrize(
    "destination_type",
    ("regular", "symlink", "hardlink"),
)
def test_store_preserves_existing_destination_when_copy_fails(
    tmp_path,
    monkeypatch,
    destination_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    fixed_uuid = UUID(int=1)

    existing = managed_directory / (
        f"{fixed_uuid.hex}_{source.name}"
    )

    if destination_type == "regular":
        existing.write_bytes(b"protected image")
    elif destination_type == "symlink":
        existing.symlink_to(protected)
    else:
        existing.hardlink_to(protected)

    original_stat = existing.lstat()

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.uuid4",
        lambda: fixed_uuid,
    )

    copy_error = OSError("Simulated copy failure")

    def failing_copy(_source_path, destination_path):
        destination_path.write_bytes(b"partial image")
        raise copy_error

    storage = PublicationImageStorage(managed_directory)

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.shutil.copy2",
        side_effect=failing_copy,
    ):
        with pytest.raises(OSError) as exc_info:
            storage.store(ImageAttachment(path=source))

    assert exc_info.value is copy_error

    assert set(managed_directory.iterdir()) == {existing}
    assert existing.lstat().st_ino == original_stat.st_ino
    assert existing.read_bytes() == b"protected image"
    assert protected.read_bytes() == b"protected image"
    assert source.read_bytes() == b"source image"

    if destination_type == "symlink":
        assert existing.is_symlink()
        assert existing.readlink() == protected
    elif destination_type == "hardlink":
        assert existing.samefile(protected)

@pytest.mark.parametrize(
    "replacement_type",
    ("regular", "symlink", "hardlink"),
)
def test_store_preserves_replaced_destination_on_failure(
    tmp_path,
    replacement_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    copy_error = OSError("Simulated copy failure")

    replaced_paths = []

    def failing_copy(_source_path, destination_path):
        destination_path.unlink()

        if replacement_type == "regular":
            destination_path.write_bytes(b"replacement image")
        elif replacement_type == "symlink":
            destination_path.symlink_to(protected)
        else:
            destination_path.hardlink_to(protected)

        replaced_paths.append(destination_path)

        raise copy_error

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.shutil.copy2",
        side_effect=failing_copy,
    ):
        with pytest.raises(OSError) as exc_info:
            storage.store(ImageAttachment(path=source))

    assert exc_info.value is copy_error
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

    assert protected.read_bytes() == b"protected image"
    assert source.read_bytes() == b"source image"

@pytest.mark.parametrize(
    "replacement_type",
    ("regular", "symlink", "hardlink", "source_hardlink"),
)
def test_store_rejects_replaced_staged_image(
    tmp_path,
    replacement_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    replaced_paths = []

    def replacing_copy(_source_path, destination_path):
        destination_path.unlink()

        if replacement_type == "regular":
            destination_path.write_bytes(b"replacement image")
        elif replacement_type == "symlink":
            destination_path.symlink_to(protected)
        elif replacement_type == "hardlink":
            destination_path.hardlink_to(protected)
        else:
            destination_path.hardlink_to(source)

        replaced_paths.append(destination_path)

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.shutil.copy2",
        side_effect=replacing_copy,
    ):
        with pytest.raises(
            ValueError,
            match="Staged image ownership changed",
        ):
            storage.store(ImageAttachment(path=source))

    assert len(replaced_paths) == 1

    replacement = replaced_paths[0]

    assert replacement.is_file()
    assert replacement.parent.parent == managed_directory

    assert set(managed_directory.iterdir()) == {
        replacement.parent,
    }

    assert set(replacement.parent.iterdir()) == {
        replacement,
    }

    assert source.read_bytes() == b"source image"
    assert protected.read_bytes() == b"protected image"

    if replacement_type == "regular":
        assert replacement.read_bytes() == b"replacement image"
    elif replacement_type == "symlink":
        assert replacement.is_symlink()
        assert replacement.readlink() == protected
    elif replacement_type == "hardlink":
        assert replacement.samefile(protected)
    else:
        assert replacement.samefile(source)


def test_store_rejects_empty_staged_image(tmp_path) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.shutil.copy2",
        return_value=None,
    ):
        with pytest.raises(
            ValueError,
            match="Empty staged publication image",
        ):
            storage.store(ImageAttachment(path=source))

    assert not tuple(managed_directory.iterdir())
    assert source.read_bytes() == b"source image"

def test_store_publishes_only_completed_image(
    tmp_path,
    monkeypatch,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"complete image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    original_hardlink = Path.hardlink_to
    published_paths = []

    def inspect_publication(destination, staged_path):
        assert destination.parent == managed_directory
        assert staged_path.parent.parent == managed_directory
        assert not destination.exists()

        assert staged_path.read_bytes() == b"complete image"
        assert staged_path.stat().st_nlink == 1
        assert not staged_path.samefile(source)

        assert set(managed_directory.iterdir()) == {
            staged_path.parent,
        }

        original_hardlink(destination, staged_path)

        assert destination.samefile(staged_path)

        published_paths.append(destination)

    monkeypatch.setattr(
        Path,
        "hardlink_to",
        inspect_publication,
    )

    stored = storage.store(ImageAttachment(path=source))

    assert published_paths == [stored.path]
    assert set(managed_directory.iterdir()) == {stored.path}
    assert stored.path.read_bytes() == b"complete image"
    assert stored.path.stat().st_nlink == 1
    assert source.read_bytes() == b"complete image"


def test_store_removes_staging_when_publication_fails(
    tmp_path,
    monkeypatch,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    existing = managed_directory / "existing.png"
    existing.write_bytes(b"existing image")

    storage = PublicationImageStorage(managed_directory)

    publication_error = OSError("Simulated hardlink failure")
    attempted_paths = []

    def failing_hardlink(destination, staged_path):
        assert staged_path.read_bytes() == b"source image"
        assert not destination.exists()

        attempted_paths.append(destination)

        raise publication_error

    monkeypatch.setattr(
        Path,
        "hardlink_to",
        failing_hardlink,
    )

    with pytest.raises(OSError) as exc_info:
        storage.store(ImageAttachment(path=source))

    assert exc_info.value is publication_error
    assert len(attempted_paths) == 1
    assert not attempted_paths[0].exists()

    assert set(managed_directory.iterdir()) == {existing}
    assert existing.read_bytes() == b"existing image"
    assert source.read_bytes() == b"source image"

@pytest.mark.parametrize(
    "change_type",
    ("unchanged", "missing", "modified", "additional_hardlink"),
)
def test_rollback_respects_managed_image_ownership(
    tmp_path,
    change_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(ImageAttachment(path=source))
    identity = storage.capture_identity(stored)

    additional_link = tmp_path / "additional.png"

    if change_type == "missing":
        stored.path.unlink()
    elif change_type == "modified":
        stored.path.write_bytes(b"modified image")
    elif change_type == "additional_hardlink":
        additional_link.hardlink_to(stored.path)

    storage.rollback(stored, identity)

    if change_type in ("unchanged", "missing"):
        assert not stored.path.exists()
        assert not tuple(managed_directory.iterdir())
    elif change_type == "modified":
        assert stored.path.read_bytes() == b"modified image"
    else:
        assert stored.path.read_bytes() == b"source image"
        assert additional_link.samefile(stored.path)

    assert source.read_bytes() == b"source image"


def test_rollback_preserves_replacement_on_repeated_cleanup(
    tmp_path,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(ImageAttachment(path=source))
    identity = storage.capture_identity(stored)

    storage.rollback(stored, identity)

    assert not stored.path.exists()

    stored.path.write_bytes(b"replacement image")

    storage.rollback(stored, identity)

    assert stored.path.read_bytes() == b"replacement image"
    assert source.read_bytes() == b"source image"


def test_rollback_preserves_image_when_unlink_fails(
    tmp_path,
    monkeypatch,
    caplog,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(ImageAttachment(path=source))
    identity = storage.capture_identity(stored)

    original_unlink = Path.unlink
    attempted_paths = []

    def failing_unlink(path, *args, **kwargs):
        if path == stored.path:
            attempted_paths.append(path)
            raise OSError("Simulated rollback failure")

        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        failing_unlink,
    )

    storage.rollback(stored, identity)

    assert attempted_paths == [stored.path]
    assert stored.path.read_bytes() == b"source image"
    assert source.read_bytes() == b"source image"

    assert (
            "Could not roll back managed publication image"
            in caplog.text
    )

    assert "OSError" in caplog.text
    assert "Simulated rollback failure" not in caplog.text
    assert str(tmp_path) not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )

def test_rollback_preserves_same_size_modified_image(
    tmp_path,
    monkeypatch,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"original image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(ImageAttachment(path=source))
    identity = storage.capture_identity(stored)

    original_stat = stored.path.lstat()
    original_lstat = Path.lstat

    stored.path.write_bytes(b"modified image")

    assert stored.path.stat().st_size == original_stat.st_size

    def unchanged_metadata(path):
        if path == stored.path:
            return original_stat

        return original_lstat(path)

    monkeypatch.setattr(
        Path,
        "lstat",
        unchanged_metadata,
    )

    storage.rollback(stored, identity)

    assert stored.path.is_file()
    assert stored.path.read_bytes() == b"modified image"
    assert source.read_bytes() == b"original image"

def test_store_removes_owned_image_when_identity_capture_fails(
    tmp_path,
    monkeypatch,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    existing = managed_directory / "existing.png"
    existing.write_bytes(b"existing image")

    storage = PublicationImageStorage(managed_directory)

    identity_error = OSError("Simulated identity capture failure")
    attempted_paths = []

    def failing_capture(image):
        attempted_paths.append(image.path)

        assert image.path.read_bytes() == b"source image"

        raise identity_error

    monkeypatch.setattr(
        storage,
        "capture_identity",
        failing_capture,
    )

    with pytest.raises(OSError) as exc_info:
        storage.store(ImageAttachment(path=source))

    assert exc_info.value is identity_error
    assert len(attempted_paths) == 1
    assert not attempted_paths[0].exists()

    assert set(managed_directory.iterdir()) == {existing}
    assert existing.read_bytes() == b"existing image"
    assert source.read_bytes() == b"source image"

def test_store_owned_returns_valid_rollback_identity(
    tmp_path,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored, identity = storage.store_owned(
        ImageAttachment(path=source)
    )

    assert stored.path.read_bytes() == b"source image"
    assert identity == storage.capture_identity(stored)
    assert stored.path.stat().st_nlink == 1

    assert set(managed_directory.iterdir()) == {
        stored.path,
    }

    storage.rollback(stored, identity)

    assert not stored.path.exists()
    assert not tuple(managed_directory.iterdir())
    assert source.read_bytes() == b"source image"


@pytest.mark.parametrize(
    "replacement_type",
    ("regular", "symlink", "hardlink"),
)
def test_store_owned_rejects_replacement_during_identity_capture(
    tmp_path,
    monkeypatch,
    replacement_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    protected = tmp_path / "protected.png"
    protected.write_bytes(b"protected image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    original_capture = storage.capture_identity
    replaced_paths = []

    def replacing_capture(image):
        image.path.unlink()

        if replacement_type == "regular":
            image.path.write_bytes(b"replacement image")
        elif replacement_type == "symlink":
            image.path.symlink_to(protected)
        else:
            image.path.hardlink_to(protected)

        replaced_paths.append(image.path)

        return original_capture(image)

    monkeypatch.setattr(
        storage,
        "capture_identity",
        replacing_capture,
    )

    with pytest.raises(
        ValueError,
        match=(
            "Managed publication image ownership changed"
            "|Invalid managed publication image"
        ),
    ):
        storage.store_owned(ImageAttachment(path=source))

    assert len(replaced_paths) == 1

    replacement = replaced_paths[0]

    assert set(managed_directory.iterdir()) == {
        replacement,
    }

    if replacement_type == "regular":
        assert replacement.read_bytes() == b"replacement image"
    elif replacement_type == "symlink":
        assert replacement.is_symlink()
        assert replacement.readlink() == protected
    else:
        assert replacement.samefile(protected)

    assert source.read_bytes() == b"source image"
    assert protected.read_bytes() == b"protected image"

@pytest.mark.parametrize(
    "change_type",
    ("replacement", "modification"),
)
def test_capture_identity_rejects_changes_during_fingerprinting(
    tmp_path,
    monkeypatch,
    change_type: str,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    storage = PublicationImageStorage(managed_directory)

    stored = storage.store(ImageAttachment(path=source))

    from hashlib import sha256

    original_digest = sha256
    changed_paths = []

    class ChangingDigest:
        def __init__(self) -> None:
            self._digest = original_digest()

        def update(self, chunk: bytes) -> None:
            self._digest.update(chunk)

            if changed_paths:
                return

            if change_type == "replacement":
                displaced_path = stored.path.with_name(
                    "displaced_" + stored.path.name
                )
                stored.path.rename(displaced_path)
                stored.path.write_bytes(b"replacement image")
            else:
                stored.path.write_bytes(b"modified image")

            changed_paths.append(stored.path)

        def hexdigest(self) -> str:
            return self._digest.hexdigest()

    monkeypatch.setattr(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.sha256",
        ChangingDigest,
    )

    with pytest.raises(
        ValueError,
        match="Managed publication image changed during fingerprinting",
    ):
        storage.capture_identity(stored)

    assert changed_paths == [stored.path]

    if change_type == "replacement":
        assert stored.path.read_bytes() == b"replacement image"

        displaced = stored.path.with_name(
            "displaced_" + stored.path.name
        )

        assert displaced.read_bytes() == b"source image"
    else:
        assert stored.path.read_bytes() == b"modified image"

    assert source.read_bytes() == b"source image"

@pytest.mark.parametrize(
    "interruption_type",
    (KeyboardInterrupt, SystemExit),
)
@pytest.mark.parametrize(
    "cleanup_fails",
    (False, True),
)
def test_store_preserves_copy_interruption(
    tmp_path,
    monkeypatch,
    caplog,
    interruption_type,
    cleanup_fails: bool,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    existing = managed_directory / "existing.png"
    existing.write_bytes(b"existing image")

    storage = PublicationImageStorage(managed_directory)

    interruption = interruption_type("Simulated copy interruption")

    staged_paths = []
    cleanup_attempts = []

    original_unlink = Path.unlink

    def interrupted_copy(_source_path, destination_path):
        staged_paths.append(destination_path)

        destination_path.write_bytes(b"partial image")

        raise interruption

    def controlled_unlink(path, *args, **kwargs):
        if path in staged_paths:
            cleanup_attempts.append(path)

            if cleanup_fails:
                raise OSError("Simulated cleanup failure")

        return original_unlink(path, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        controlled_unlink,
    )

    with patch(
        "socialflow.modules.posts.repositories."
        "publication_image_storage.shutil.copy2",
        side_effect=interrupted_copy,
    ):
        with pytest.raises(interruption_type) as exc_info:
            storage.store_owned(ImageAttachment(path=source))

    assert exc_info.value is interruption
    assert len(staged_paths) == 1

    staged_path = staged_paths[0]

    assert cleanup_attempts == [staged_path]
    assert source.read_bytes() == b"source image"
    assert existing.read_bytes() == b"existing image"

    if cleanup_fails:
        assert staged_path.read_bytes() == b"partial image"

        assert set(managed_directory.iterdir()) == {
            existing,
            staged_path.parent,
        }

        assert (
            "Could not remove owned publication image"
            in caplog.text
        )

        assert "OSError" in caplog.text
        assert "Simulated cleanup failure" not in caplog.text
        assert str(interruption) not in caplog.text
        assert str(tmp_path) not in caplog.text
        assert "Traceback" not in caplog.text

        assert all(
            record.exc_info is None
            for record in caplog.records
        )

        original_unlink(staged_path)
        staged_path.parent.rmdir()
    else:
        assert not staged_path.exists()
        assert not staged_path.parent.exists()

    assert set(managed_directory.iterdir()) == {existing}

@pytest.mark.parametrize(
    "cleanup_operation",
    ("unlink", "rmdir"),
)
@pytest.mark.parametrize(
    "persistent_failure",
    (False, True),
)
def test_store_rolls_back_on_staging_cleanup_failure(
    tmp_path,
    monkeypatch,
    caplog,
    cleanup_operation: str,
    persistent_failure: bool,
) -> None:
    source = tmp_path / "photo.png"
    source.write_bytes(b"source image")

    managed_directory = tmp_path / "managed"
    managed_directory.mkdir()

    existing = managed_directory / "existing.png"
    existing.write_bytes(b"existing image")

    storage = PublicationImageStorage(managed_directory)

    cleanup_error = OSError("Simulated staging cleanup failure")

    staged_paths = []
    published_paths = []
    cleanup_attempts = []

    original_hardlink = Path.hardlink_to
    original_unlink = Path.unlink
    original_rmdir = Path.rmdir

    def recording_hardlink(destination, linked_path):
        original_hardlink(destination, linked_path)

        staged_paths.append(linked_path)
        published_paths.append(destination)

    def controlled_unlink(path, *args, **kwargs):
        if (
            cleanup_operation == "unlink"
            and path in staged_paths
        ):
            cleanup_attempts.append(path)

            if persistent_failure or len(cleanup_attempts) == 1:
                raise cleanup_error

        return original_unlink(path, *args, **kwargs)

    def controlled_rmdir(path):
        if (
                cleanup_operation == "rmdir"
                and any(
            candidate_path.parent == path
            for candidate_path in staged_paths
        )
        ):
            cleanup_attempts.append(path)

            if persistent_failure or len(cleanup_attempts) == 1:
                raise cleanup_error

        return original_rmdir(path)

    monkeypatch.setattr(
        Path,
        "hardlink_to",
        recording_hardlink,
    )

    monkeypatch.setattr(
        Path,
        "unlink",
        controlled_unlink,
    )

    monkeypatch.setattr(
        Path,
        "rmdir",
        controlled_rmdir,
    )

    with pytest.raises(OSError) as exc_info:
        storage.store_owned(ImageAttachment(path=source))

    assert exc_info.value is cleanup_error

    assert len(staged_paths) == 1
    assert len(published_paths) == 1
    assert len(cleanup_attempts) == 2

    staged_path = staged_paths[0]
    published_path = published_paths[0]

    assert not published_path.exists()
    assert source.read_bytes() == b"source image"
    assert existing.read_bytes() == b"existing image"

    if persistent_failure:
        assert staged_path.parent.is_dir()

        assert set(managed_directory.iterdir()) == {
            existing,
            staged_path.parent,
        }

        if cleanup_operation == "unlink":
            assert staged_path.read_bytes() == b"source image"

            assert (
                "Could not remove owned publication image"
                in caplog.text
            )

            assert "OSError" in caplog.text
            assert str(cleanup_error) not in caplog.text
            assert str(tmp_path) not in caplog.text
            assert "Traceback" not in caplog.text

            assert all(
                record.exc_info is None
                for record in caplog.records
            )

            original_unlink(staged_path)
        else:
            assert not staged_path.exists()

            assert (
                "Could not remove publication image staging directory"
                in caplog.text
            )

            assert "OSError" in caplog.text
            assert str(cleanup_error) not in caplog.text
            assert str(tmp_path) not in caplog.text
            assert "Traceback" not in caplog.text

            assert all(
                record.exc_info is None
                for record in caplog.records
            )

        original_rmdir(staged_path.parent)
    else:
        assert not staged_path.exists()
        assert not staged_path.parent.exists()

    assert set(managed_directory.iterdir()) == {existing}