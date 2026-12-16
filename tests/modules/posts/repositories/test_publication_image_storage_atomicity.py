"""Publication image storage atomicity tests."""

import pytest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID
from socialflow.modules.posts.models.image_attachment import ImageAttachment
from socialflow.modules.posts.repositories.publication_image_storage import (
    PublicationImageStorage,
)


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
