"""Publication image storage basic tests."""

import pytest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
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
