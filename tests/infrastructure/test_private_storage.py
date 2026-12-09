import os
import stat

import pytest

from socialflow.infrastructure.storage.private_storage import (
    ensure_private_directory,
    read_private_text,
    secure_existing_file,
)

pytestmark = pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)


def test_creates_private_directory(tmp_path) -> None:
    directory = tmp_path / "socialflow"

    previous_umask = os.umask(0o022)

    try:
        ensure_private_directory(directory)
    finally:
        os.umask(previous_umask)

    assert directory.is_dir()
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700


def test_secures_existing_directory(tmp_path) -> None:
    directory = tmp_path / "socialflow"
    directory.mkdir()
    directory.chmod(0o755)

    existing_file = directory / "existing.json"
    existing_file.write_text("[]", encoding="utf-8")

    ensure_private_directory(directory)

    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert existing_file.read_text(encoding="utf-8") == "[]"


def test_preserves_parent_directory_permissions(tmp_path) -> None:
    parent = tmp_path / "shared"
    parent.mkdir()
    parent.chmod(0o755)

    directory = parent / "socialflow"

    ensure_private_directory(directory)

    assert stat.S_IMODE(parent.stat().st_mode) == 0o755
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700


@pytest.mark.parametrize("target_exists", [True, False])
def test_rejects_directory_symlink(
    tmp_path,
    target_exists,
) -> None:
    target = tmp_path / "external"

    if target_exists:
        target.mkdir()
        target.chmod(0o755)

    directory = tmp_path / "socialflow"
    directory.symlink_to(target, target_is_directory=True)

    with pytest.raises(OSError):
        ensure_private_directory(directory)

    assert directory.is_symlink()

    if target_exists:
        assert stat.S_IMODE(target.stat().st_mode) == 0o755
        assert list(target.iterdir()) == []
    else:
        assert not target.exists()


def test_rejects_regular_file_as_directory(tmp_path) -> None:
    directory = tmp_path / "socialflow"
    directory.write_text("Unrelated content", encoding="utf-8")
    directory.chmod(0o644)

    with pytest.raises(OSError):
        ensure_private_directory(directory)

    assert directory.read_text(
        encoding="utf-8"
    ) == "Unrelated content"
    assert stat.S_IMODE(directory.stat().st_mode) == 0o644


def test_repeated_directory_preparation(tmp_path) -> None:
    directory = tmp_path / "socialflow"

    ensure_private_directory(directory)
    ensure_private_directory(directory)

    assert directory.is_dir()
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700

def test_reads_private_text_preserving_content(tmp_path) -> None:
    file_path = tmp_path / "accounts.json"
    content = '{"name": "Hrvatska — čćžšđ"}'

    file_path.write_text(content, encoding="utf-8")
    file_path.chmod(0o644)

    assert read_private_text(file_path) == content
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o600


def test_private_read_preserves_missing_file(tmp_path) -> None:
    file_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        read_private_text(file_path)

    assert not file_path.exists()


@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
def test_private_read_rejects_unsafe_links(
    tmp_path,
    link_type,
) -> None:
    external_file = tmp_path / "external.json"
    external_file.write_text("Unrelated content", encoding="utf-8")
    external_file.chmod(0o644)

    file_path = tmp_path / "accounts.json"

    if link_type == "symlink":
        file_path.symlink_to(external_file)
    else:
        os.link(external_file, file_path)

    with pytest.raises(OSError):
        read_private_text(file_path)

    assert external_file.read_text(
        encoding="utf-8"
    ) == "Unrelated content"

    assert stat.S_IMODE(external_file.stat().st_mode) == 0o644


def test_private_read_rejects_dangling_symlink(tmp_path) -> None:
    target = tmp_path / "missing.json"
    file_path = tmp_path / "accounts.json"
    file_path.symlink_to(target)

    with pytest.raises(OSError) as error:
        read_private_text(file_path)

    assert not isinstance(error.value, FileNotFoundError)
    assert file_path.is_symlink()
    assert not target.exists()


def test_private_read_rejects_fifo(tmp_path) -> None:
    file_path = tmp_path / "accounts.json"
    os.mkfifo(file_path, 0o600)

    with pytest.raises(OSError):
        read_private_text(file_path)

    assert stat.S_ISFIFO(file_path.lstat().st_mode)


def test_private_read_rejects_directory(tmp_path) -> None:
    file_path = tmp_path / "accounts.json"
    file_path.mkdir()
    file_path.chmod(0o755)

    with pytest.raises(OSError):
        read_private_text(file_path)

    assert file_path.is_dir()
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o755


def test_private_read_rejects_invalid_utf8(tmp_path) -> None:
    file_path = tmp_path / "accounts.json"
    file_path.write_bytes(b"\xff\xfe")

    with pytest.raises(UnicodeDecodeError):
        read_private_text(file_path)

def test_secures_existing_file_without_changing_content(
    tmp_path,
) -> None:
    file_path = tmp_path / "accounts.json"
    content = b'{"accounts": []}'

    file_path.write_bytes(content)
    file_path.chmod(0o644)

    secure_existing_file(file_path)

    assert file_path.read_bytes() == content
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o600


def test_secure_existing_file_allows_missing_file(
    tmp_path,
) -> None:
    file_path = tmp_path / "missing.json"

    secure_existing_file(file_path)

    assert not file_path.exists()


@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
def test_secure_existing_file_rejects_unsafe_links(
    tmp_path,
    link_type,
) -> None:
    external_file = tmp_path / "external.json"
    external_file.write_bytes(b"Unrelated content")
    external_file.chmod(0o644)

    file_path = tmp_path / "accounts.json"

    if link_type == "symlink":
        file_path.symlink_to(external_file)
    else:
        os.link(external_file, file_path)

    with pytest.raises(OSError):
        secure_existing_file(file_path)

    assert file_path.exists()
    assert external_file.read_bytes() == b"Unrelated content"
    assert stat.S_IMODE(external_file.stat().st_mode) == 0o644


def test_secure_existing_file_rejects_dangling_symlink(
    tmp_path,
) -> None:
    target = tmp_path / "missing.json"
    file_path = tmp_path / "accounts.json"
    file_path.symlink_to(target)

    with pytest.raises(OSError) as error:
        secure_existing_file(file_path)

    assert not isinstance(error.value, FileNotFoundError)
    assert file_path.is_symlink()
    assert not target.exists()


def test_secure_existing_file_rejects_fifo(tmp_path) -> None:
    file_path = tmp_path / "accounts.json"
    os.mkfifo(file_path, 0o644)

    with pytest.raises(OSError):
        secure_existing_file(file_path)

    assert stat.S_ISFIFO(file_path.lstat().st_mode)


def test_secure_existing_file_rejects_directory(
    tmp_path,
) -> None:
    file_path = tmp_path / "accounts.json"
    file_path.mkdir()
    file_path.chmod(0o755)

    with pytest.raises(OSError):
        secure_existing_file(file_path)

    assert file_path.is_dir()
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o755


def test_secure_existing_file_does_not_decode_content(
    tmp_path,
) -> None:
    file_path = tmp_path / "accounts.json"
    content = b"\xff\xfe"

    file_path.write_bytes(content)
    file_path.chmod(0o644)

    secure_existing_file(file_path)

    assert file_path.read_bytes() == content
    assert stat.S_IMODE(file_path.stat().st_mode) == 0o600