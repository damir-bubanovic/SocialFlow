from dataclasses import replace

import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.errors import (
    AccountNotFoundError,
    InvalidAccountError,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_instagram_account_identity import (
    InstagramIdentityCleanupIncompleteError,
    UpdateInstagramAccountIdentity,
)


class FakeCredentialStore(CredentialStore):
    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_save = False
        self.fail_save_after_write = False
        self.fail_delete = False

    def save(self, key: str, secret: str) -> None:
        if self.fail_save:
            raise OSError("Simulated credential save failure")

        self.secrets[key] = secret

        if self.fail_save_after_write:
            raise OSError("Simulated failure after credential write")

    def get(self, key: str) -> str | None:
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        if self.fail_delete:
            raise OSError("Simulated credential deletion failure")

        self.secrets.pop(key, None)


@pytest.fixture
def identity_update(tmp_path):
    repository = InMemoryAccountRepository()

    current = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="original_user",
        ),
    )
    repository.add(current)

    updated = Account(
        name="Updated Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="replacement_user",
        ),
    )

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    store = FakeCredentialStore()

    old_key = InstagramCredentialKeys.identity_bound_access_token(
        current
    )
    new_key = InstagramCredentialKeys.identity_bound_access_token(
        replace(updated, id=current.id)
    )
    store.save(old_key, "original-token")

    service = UpdateInstagramAccountIdentity(
        update_account=UpdateAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )

    recovery = RemoveAccountWithCredentialCleanup(
        remove_account=RemoveAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )

    return (
        repository,
        current,
        updated,
        journal,
        store,
        old_key,
        new_key,
        service,
        recovery,
    )


def test_identity_update_preserves_uuid_and_replaces_token(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    service.execute(current, updated, "  replacement-token  ")

    assert repository.all() == (
        replace(updated, id=current.id),
    )
    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert journal.all() == ()


def test_identity_update_records_intent_before_writing_token(
    identity_update,
    monkeypatch,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    original_save = store.save
    original_update = repository.update

    def checked_save(key, secret):
        assert set(journal.all()) == {old_key, new_key}
        assert repository.all() == (current,)
        original_save(key, secret)

    def checked_update(previous, replacement):
        assert set(journal.all()) == {old_key, new_key}
        assert store.secrets[old_key] == "original-token"
        assert store.secrets[new_key] == "replacement-token"
        original_update(previous, replacement)

    monkeypatch.setattr(store, "save", checked_save)
    monkeypatch.setattr(repository, "update", checked_update)

    service.execute(current, updated, "replacement-token")

    assert journal.all() == ()
    assert store.secrets == {
        new_key: "replacement-token",
    }


@pytest.mark.parametrize(
    "failure_after_write",
    [False, True],
)
def test_identity_update_save_failure_preserves_original_identity(
    identity_update,
    failure_after_write,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    store.fail_save = not failure_after_write
    store.fail_save_after_write = failure_after_write

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets[old_key] == "original-token"

    store.fail_save = False
    store.fail_save_after_write = False

    recovery.recover_pending()

    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


def test_identity_update_metadata_failure_preserves_original_token(
    identity_update,
    monkeypatch,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    def fail_update(_current, _updated):
        raise OSError("Simulated metadata failure")

    monkeypatch.setattr(repository, "update", fail_update)

    with pytest.raises(OSError, match="Simulated metadata failure"):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets[old_key] == "original-token"

    recovery.recover_pending()

    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


def test_identity_update_failure_after_metadata_write_preserves_new_token(
    identity_update,
    monkeypatch,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    original_update = repository.update

    def persist_then_fail(previous, replacement):
        original_update(previous, replacement)
        raise OSError("Simulated post-persistence failure")

    monkeypatch.setattr(repository, "update", persist_then_fail)

    with pytest.raises(OSError, match="Simulated post-persistence failure"):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (
        replace(updated, id=current.id),
    )
    assert store.secrets[new_key] == "replacement-token"

    recovery.recover_pending()

    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert journal.all() == ()


def test_identity_update_cleanup_failure_is_recoverable(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    store.fail_delete = True

    with pytest.raises(InstagramIdentityCleanupIncompleteError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (
        replace(updated, id=current.id),
    )
    assert store.secrets[new_key] == "replacement-token"
    assert old_key in journal.all()

    store.fail_delete = False
    recovery.recover_pending()

    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("failed_write", [1, 2])
def test_identity_update_journal_failure_prevents_metadata_change(
    identity_update,
    monkeypatch,
    failed_write,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    original_add = journal.add
    write_count = 0

    def fail_add(key):
        nonlocal write_count
        write_count += 1

        if write_count == failed_write:
            raise OSError("Simulated journal failure")

        original_add(key)

    monkeypatch.setattr(journal, "add", fail_add)

    with pytest.raises(OSError, match="Simulated journal failure"):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }

    recovery.recover_pending()

    assert journal.all() == ()


@pytest.mark.parametrize("token", ["", " ", "\t\n"])
def test_identity_update_rejects_blank_replacement_token(
    identity_update,
    token,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    with pytest.raises(InvalidAccountError):
        service.execute(current, updated, token)

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("user_id", ["", "me", "123:456", "１２３"])
def test_identity_update_rejects_invalid_replacement_identity(
    identity_update,
    user_id,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    updated = replace(
        updated,
        instagram_config=InstagramAccountConfig(
            instagram_user_id=user_id,
            username="replacement_user",
        ),
    )

    with pytest.raises(InvalidAccountError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


def test_identity_update_rejects_unchanged_identity(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    updated = replace(
        updated,
        instagram_config=current.instagram_config,
    )

    with pytest.raises(InvalidAccountError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


def test_identity_update_rejects_missing_current_account(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    repository.remove(current)

    with pytest.raises(AccountNotFoundError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == ()
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("pending_identity", ["old", "new"])
def test_identity_update_rejects_pending_cleanup_conflict(
    identity_update,
    pending_identity,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    pending_key = (
        old_key if pending_identity == "old" else new_key
    )
    journal.add(pending_key)

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == (pending_key,)


def test_identity_update_rejects_unexpected_existing_replacement_token(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    store.save(new_key, "unexpected-existing-token")

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
        new_key: "unexpected-existing-token",
    }
    assert journal.all() == ()


def test_identity_update_rejects_unmigrated_legacy_token(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    legacy_key = InstagramCredentialKeys.access_token(current)
    store.save(legacy_key, "legacy-token")

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
        legacy_key: "legacy-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
    ],
)
def test_identity_update_rejects_platform_conversion(
    identity_update,
    destination,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    updated = replace(updated, destination=destination)

    with pytest.raises(InvalidAccountError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()

@pytest.mark.parametrize("failed_key", ["old", "new"])
def test_identity_update_recovers_failed_journal_removal(
    identity_update,
    monkeypatch,
    failed_key,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    original_remove = journal.remove

    target_key = (
        old_key if failed_key == "old" else new_key
    )

    def fail_remove(key):
        if key == target_key:
            raise OSError("Simulated journal removal failure")

        original_remove(key)

    monkeypatch.setattr(journal, "remove", fail_remove)

    with pytest.raises(InstagramIdentityCleanupIncompleteError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (
        replace(updated, id=current.id),
    )
    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert target_key in journal.all()

    monkeypatch.setattr(journal, "remove", original_remove)

    recovery.recover_pending()

    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("failed_key", ["legacy", "new"])
def test_identity_update_credential_inspection_failure_is_safe(
    identity_update,
    monkeypatch,
    failed_key,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    original_get = store.get

    target_key = (
        InstagramCredentialKeys.access_token(current)
        if failed_key == "legacy"
        else new_key
    )

    def fail_get(key):
        if key == target_key:
            raise OSError("Simulated credential inspection failure")

        return original_get(key)

    monkeypatch.setattr(store, "get", fail_get)

    with pytest.raises(CredentialStorageError) as exc_info:
        service.execute(current, updated, "replacement-token")

    assert isinstance(exc_info.value.__cause__, OSError)
    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("metadata_persisted", [False, True])
def test_identity_update_retains_intent_when_metadata_outcome_is_uncertain(
    identity_update,
    monkeypatch,
    metadata_persisted,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    original_update = repository.update

    def uncertain_update(previous, replacement):
        if metadata_persisted:
            original_update(previous, replacement)

        raise OSError("Simulated uncertain metadata failure")

    monkeypatch.setattr(
        repository,
        "update",
        uncertain_update,
    )

    with pytest.raises(
        OSError,
        match="Simulated uncertain metadata failure",
    ):
        service.execute(current, updated, "replacement-token")

    assert store.secrets == {
        old_key: "original-token",
        new_key: "replacement-token",
    }
    assert set(journal.all()) == {old_key, new_key}

    recovery.recover_pending()

    if metadata_persisted:
        assert repository.all() == (
            replace(updated, id=current.id),
        )
        assert store.secrets == {
            new_key: "replacement-token",
        }
    else:
        assert repository.all() == (current,)
        assert store.secrets == {
            old_key: "original-token",
        }

    assert journal.all() == ()


def test_identity_update_rejects_pending_legacy_cleanup(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    legacy_key = InstagramCredentialKeys.access_token(current)
    journal.add(legacy_key)

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        old_key: "original-token",
    }
    assert journal.all() == (legacy_key,)

@pytest.fixture
def incomplete_identity_update(identity_update):
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, recovery,
    ) = identity_update

    incomplete = replace(current, instagram_config=None)

    repository.update(current, incomplete)
    store.delete(old_key)

    legacy_key = InstagramCredentialKeys.access_token(incomplete)

    return (
        repository, incomplete, updated, journal, store,
        legacy_key, new_key, service, recovery,
    )


@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
        InstagramAccountConfig("１２３", ""),
    ],
)
@pytest.mark.parametrize("has_legacy_token", [False, True])
def test_incomplete_identity_repair(
    incomplete_identity_update,
    config,
    has_legacy_token,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, new_key, service, _recovery,
    ) = incomplete_identity_update

    incomplete = replace(current, instagram_config=config)
    repository.update(current, incomplete)

    if has_legacy_token:
        store.save(legacy_key, "unverified-legacy-token")

    service.execute(
        incomplete,
        updated,
        "  replacement-token  ",
    )

    assert repository.all() == (
        replace(updated, id=current.id),
    )
    assert store.secrets == {
        new_key: "replacement-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("token", ["", " ", "\t\n"])
def test_incomplete_identity_repair_requires_replacement_token(
    incomplete_identity_update,
    token,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, _new_key, service, _recovery,
    ) = incomplete_identity_update

    store.save(legacy_key, "unverified-legacy-token")

    with pytest.raises(InvalidAccountError):
        service.execute(current, updated, token)

    assert repository.all() == (current,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("failure_after_write", [False, True])
def test_incomplete_identity_repair_recovers_failed_token_save(
    incomplete_identity_update,
    failure_after_write,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, new_key, service, recovery,
    ) = incomplete_identity_update

    store.save(legacy_key, "unverified-legacy-token")

    store.fail_save = not failure_after_write
    store.fail_save_after_write = failure_after_write

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert journal.all() == (new_key,)
    assert store.secrets[legacy_key] == "unverified-legacy-token"

    store.fail_save = False
    store.fail_save_after_write = False

    recovery.recover_pending()

    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert journal.all() == ()


def test_incomplete_identity_repair_recovers_failed_legacy_deletion(
    incomplete_identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, new_key, service, recovery,
    ) = incomplete_identity_update

    store.save(legacy_key, "unverified-legacy-token")
    store.fail_delete = True

    with pytest.raises(CredentialStorageError):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
        new_key: "replacement-token",
    }
    assert journal.all() == (new_key,)

    store.fail_delete = False
    recovery.recover_pending()

    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert journal.all() == ()


@pytest.mark.parametrize("metadata_persisted", [False, True])
def test_incomplete_identity_repair_recovers_metadata_failure(
    incomplete_identity_update,
    monkeypatch,
    metadata_persisted,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, new_key, service, recovery,
    ) = incomplete_identity_update

    store.save(legacy_key, "unverified-legacy-token")

    original_update = repository.update

    def uncertain_update(previous, replacement):
        assert legacy_key not in store.secrets
        assert store.secrets[new_key] == "replacement-token"
        assert journal.all() == (new_key,)

        if metadata_persisted:
            original_update(previous, replacement)

        raise OSError("Simulated metadata failure")

    monkeypatch.setattr(
        repository,
        "update",
        uncertain_update,
    )

    with pytest.raises(OSError, match="Simulated metadata failure"):
        service.execute(current, updated, "replacement-token")

    assert legacy_key not in store.secrets
    assert journal.all() == (new_key,)

    recovery.recover_pending()

    if metadata_persisted:
        assert repository.all() == (
            replace(updated, id=current.id),
        )
        assert store.secrets == {
            new_key: "replacement-token",
        }
    else:
        assert repository.all() == (current,)
        assert store.secrets == {}

    assert journal.all() == ()


def test_incomplete_identity_repair_rejects_other_pending_identity(
    incomplete_identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        legacy_key, _new_key, service, _recovery,
    ) = incomplete_identity_update

    pending_key = (
        f"instagram:{current.id}:555555555:access_token"
    )

    store.save(legacy_key, "unverified-legacy-token")
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    with pytest.raises(
        CredentialStorageError,
        match="pending cleanup",
    ):
        service.execute(current, updated, "replacement-token")

    assert repository.all() == (current,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
        pending_key: "pending-token",
    }
    assert journal.all() == (pending_key,)

def test_identity_replacement_preserves_discovery_token(
    identity_update,
) -> None:
    (
        repository, current, updated, journal, store,
        old_key, new_key, service, _recovery,
    ) = identity_update

    user_key = InstagramCredentialKeys.user_access_token(current)
    store.save(user_key, "discovery-token")

    service.execute(current, updated, "replacement-token")

    assert repository.all() == (
        replace(updated, id=current.id),
    )

    assert old_key not in store.secrets
    assert store.secrets[new_key] == "replacement-token"
    assert store.secrets[user_key] == "discovery-token"
    assert journal.all() == ()