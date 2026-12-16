"""Publication image storage ownership tests."""

import pytest
from pathlib import Path
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.repositories.publication_image_storage import (
    PublicationImageStorage,
)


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
