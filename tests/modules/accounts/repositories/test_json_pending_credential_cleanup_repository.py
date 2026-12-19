import json
import os
import stat

import pytest

from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)


def test_new_journal_is_empty(tmp_path) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    assert repository.all() == ()


def test_journal_persists_pending_credential_key(tmp_path) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    repository = JsonPendingCredentialCleanupRepository(path)

    key = "facebook:12345678-1234-5678-1234-567812345678:page_access_token"

    repository.add(key)

    reloaded = JsonPendingCredentialCleanupRepository(path)

    assert reloaded.all() == (key,)


def test_journal_does_not_duplicate_pending_key(tmp_path) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    key = "facebook:12345678-1234-5678-1234-567812345678:page_access_token"

    repository.add(key)
    repository.add(key)

    assert repository.all() == (key,)


def test_journal_removes_completed_cleanup(tmp_path) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    key = "facebook:12345678-1234-5678-1234-567812345678:page_access_token"

    repository.add(key)
    repository.remove(key)

    assert repository.all() == ()


def test_journal_rejects_invalid_json(tmp_path) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    path.write_text("{invalid json", encoding="utf-8")

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(ValueError):
        repository.all()


def test_journal_rejects_unknown_credential_key(tmp_path) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    path.write_text('["unknown:credential"]', encoding="utf-8")

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(ValueError):
        repository.all()

def test_failed_temporary_file_open_preserves_journal(
    tmp_path,
    monkeypatch,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    repository = JsonPendingCredentialCleanupRepository(path)

    original_key = (
        "facebook:12345678-1234-5678-1234-567812345678:page_access_token"
    )
    new_key = (
        "wordpress:87654321-4321-8765-4321-876543218765:application_password"
    )

    repository.add(original_key)
    original_content = path.read_bytes()

    def fail_fdopen(*_args, **_kwargs):
        raise OSError("Simulated temporary file open failure")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fdopen", fail_fdopen)

        with pytest.raises(
            OSError,
            match="Simulated temporary file open failure",
        ):
            repository.add(new_key)

    assert path.read_bytes() == original_content
    assert repository.all() == (original_key,)
    assert sorted(tmp_path.iterdir()) == [path]


def test_failed_atomic_replace_preserves_journal(
    tmp_path,
    monkeypatch,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    repository = JsonPendingCredentialCleanupRepository(path)

    original_key = (
        "facebook:12345678-1234-5678-1234-567812345678:page_access_token"
    )
    new_key = (
        "wordpress:87654321-4321-8765-4321-876543218765:application_password"
    )

    repository.add(original_key)
    original_content = path.read_bytes()

    def fail_replace(_source, _destination):
        raise OSError("Simulated atomic replace failure")

    with monkeypatch.context() as patch:
        patch.setattr(os, "replace", fail_replace)

        with pytest.raises(
            OSError,
            match="Simulated atomic replace failure",
        ):
            repository.add(new_key)

    assert path.read_bytes() == original_content
    assert repository.all() == (original_key,)
    assert sorted(tmp_path.iterdir()) == [path]

@pytest.mark.parametrize(
    "invalid_data",
    [
        {},
        "facebook:12345678-1234-5678-1234-567812345678:page_access_token",
        [123],
        [None],
        ["unknown:12345678-1234-5678-1234-567812345678:token"],
        ["facebook:not-a-uuid:page_access_token"],
        ["facebook:12345678-1234-5678-1234-567812345678:wrong_type"],
        ["wordpress:12345678-1234-5678-1234-567812345678:page_access_token"],
        [
            "facebook:12345678-1234-5678-1234-567812345678:page_access_token",
            "facebook:12345678-1234-5678-1234-567812345678:page_access_token",
        ],
    ],
)
def test_journal_rejects_malformed_records(
    tmp_path,
    invalid_data,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"

    path.write_text(
        json.dumps(invalid_data),
        encoding="utf-8",
    )

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(ValueError):
        repository.all()

@pytest.mark.parametrize(
    "credential_type",
    ["access_token", "user_access_token"],
)
def test_journal_accepts_instagram_access_token_key(
    tmp_path,
    credential_type: str,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    repository = JsonPendingCredentialCleanupRepository(path)

    key = (
        "instagram:12345678-1234-5678-1234-567812345678:"
        f"{credential_type}"
    )

    repository.add(key)

    reloaded = JsonPendingCredentialCleanupRepository(path)

    assert reloaded.all() == (key,)

    reloaded.remove(key)

    assert repository.all() == ()


@pytest.mark.parametrize(
    "key",
    [
        "instagram:12345678-1234-5678-1234-567812345678:page_access_token",
        "instagram:12345678-1234-5678-1234-567812345678:application_password",
        "instagram:not-a-uuid:access_token",
        "unknown:12345678-1234-5678-1234-567812345678:access_token",
    ],
)
def test_journal_rejects_invalid_instagram_keys(tmp_path, key) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    with pytest.raises(ValueError, match="Invalid credential cleanup key"):
        repository.add(key)

@pytest.mark.parametrize(
    "instagram_user_id",
    [
        "123456789",
        "17841400000000000",
    ],
)
def test_cleanup_journal_accepts_identity_bound_instagram_key(
    tmp_path,
    instagram_user_id: str,
) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_cleanup.json"
    )

    key = (
        "instagram:12345678-1234-5678-1234-567812345678:"
        f"{instagram_user_id}:access_token"
    )

    repository.add(key)

    reloaded = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_cleanup.json"
    )

    assert reloaded.all() == (key,)

    reloaded.remove(key)

    assert repository.all() == ()


@pytest.mark.parametrize(
    "key",
    [
        "instagram:12345678-1234-5678-1234-567812345678::access_token",
        "instagram:12345678-1234-5678-1234-567812345678:me:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:123abc:access_token",
        "instagram:12345678-1234-5678-1234-567812345678: 123 :access_token",
        "instagram:12345678-1234-5678-1234-567812345678:123/456:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:123:456:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:１２３:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:١٢٣:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:+123:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:-123:access_token",
        "instagram:not-a-uuid:123456789:access_token",
        "instagram:12345678-1234-5678-1234-567812345678:123:page_access_token",
        "facebook:12345678-1234-5678-1234-567812345678:123:page_access_token",
        "wordpress:12345678-1234-5678-1234-567812345678:123:application_password",
    ],
)
def test_cleanup_journal_rejects_invalid_identity_bound_keys(
    tmp_path,
    key: str,
) -> None:
    repository = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_cleanup.json"
    )

    with pytest.raises(ValueError):
        repository.add(key)

    assert repository.all() == ()

@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_journal_creates_private_storage(tmp_path) -> None:
    directory = tmp_path / "socialflow"
    path = directory / "pending_credential_cleanup.json"
    repository = JsonPendingCredentialCleanupRepository(path)

    key = (
        "facebook:12345678-1234-5678-1234-567812345678:"
        "page_access_token"
    )

    previous_umask = os.umask(0o022)

    try:
        repository.add(key)
    finally:
        os.umask(previous_umask)

    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert repository.all() == (key,)


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
def test_journal_secures_existing_file(tmp_path) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    path.write_text("[]", encoding="utf-8")
    path.chmod(0o644)

    repository = JsonPendingCredentialCleanupRepository(path)

    assert repository.all() == ()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert path.read_text(encoding="utf-8") == "[]"


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("link_type", ["symlink", "hardlink"])
@pytest.mark.parametrize("operation", ["read", "write"])
def test_journal_rejects_unsafe_file(
    tmp_path,
    link_type,
    operation,
) -> None:
    external_file = tmp_path / "external.json"
    external_file.write_text("[]", encoding="utf-8")
    external_file.chmod(0o644)

    path = tmp_path / "pending_credential_cleanup.json"

    if link_type == "symlink":
        path.symlink_to(external_file)
    else:
        os.link(external_file, path)

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(OSError):
        if operation == "read":
            repository.all()
        else:
            repository._save([])

    assert path.exists()
    assert external_file.read_text(encoding="utf-8") == "[]"
    assert stat.S_IMODE(external_file.stat().st_mode) == 0o644
    assert sorted(tmp_path.iterdir()) == [
        external_file,
        path,
    ]


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("operation", ["read", "write"])
def test_journal_rejects_dangling_symlink(
    tmp_path,
    operation,
) -> None:
    target = tmp_path / "missing.json"
    path = tmp_path / "pending_credential_cleanup.json"
    path.symlink_to(target)

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(OSError) as error:
        if operation == "read":
            repository.all()
        else:
            repository._save([])

    assert not isinstance(error.value, FileNotFoundError)
    assert path.is_symlink()
    assert not target.exists()


@pytest.mark.skipif(
    os.name != "posix",
    reason="POSIX filesystem protection required",
)
@pytest.mark.parametrize("operation", ["read", "write"])
def test_journal_rejects_symlink_directory(
    tmp_path,
    operation,
) -> None:
    external_directory = tmp_path / "external"
    external_directory.mkdir()
    external_directory.chmod(0o755)

    external_file = (
        external_directory / "pending_credential_cleanup.json"
    )
    external_file.write_text("[]", encoding="utf-8")
    external_file.chmod(0o644)

    directory = tmp_path / "socialflow"
    directory.symlink_to(
        external_directory,
        target_is_directory=True,
    )

    repository = JsonPendingCredentialCleanupRepository(
        directory / "pending_credential_cleanup.json"
    )

    with pytest.raises(OSError):
        if operation == "read":
            repository.all()
        else:
            repository._save([])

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
@pytest.mark.parametrize("operation", ["read", "write"])
def test_journal_rejects_fifo(
    tmp_path,
    operation,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"
    os.mkfifo(path, 0o600)

    repository = JsonPendingCredentialCleanupRepository(path)

    with pytest.raises(OSError):
        if operation == "read":
            repository.all()
        else:
            repository._save([])

    assert stat.S_ISFIFO(path.lstat().st_mode)
    assert stat.S_IMODE(path.lstat().st_mode) == 0o600
    assert list(tmp_path.iterdir()) == [path]

def test_journal_accepts_facebook_user_access_token_key(
    tmp_path,
) -> None:
    path = tmp_path / "pending_credential_cleanup.json"

    repository = JsonPendingCredentialCleanupRepository(
        path
    )

    key = (
        "facebook:12345678-1234-5678-1234-567812345678"
        ":user_access_token"
    )

    repository.add(key)

    reloaded = JsonPendingCredentialCleanupRepository(
        path
    )

    assert reloaded.all() == (key,)

    reloaded.remove(key)

    assert repository.all() == ()