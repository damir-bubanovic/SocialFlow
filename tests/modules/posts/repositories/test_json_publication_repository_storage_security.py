"""JSON publication repository storage security tests."""

import os
import stat
from datetime import (
    datetime,
)
import pytest
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.repositories.json_publication_repository import (
    JsonPublicationRepository,
)

from tests.modules.posts.repositories.json_publication_repository_helpers import (
    create_publication,
)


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
