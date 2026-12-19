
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
    AccountCredentialCleanupIncompleteError,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)


class FakeCredentialStore(CredentialStore):
    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_delete = False

    def save(self, key: str, secret: str) -> None:
        self.secrets[key] = secret

    def get(self, key: str) -> str | None:
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        if self.fail_delete:
            raise OSError("Simulated credential deletion failure")
        self.secrets.pop(key, None)


def setup_cleanup(tmp_path, *, account_exists=True):
    repository = InMemoryAccountRepository()
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    if account_exists:
        repository.add(account)

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )
    store = FakeCredentialStore()

    key = InstagramCredentialKeys.access_token(account)
    store.save(key, "secret-instagram-token")

    coordinator = RemoveAccountWithCredentialCleanup(
        remove_account=RemoveAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )

    return coordinator, repository, journal, store, account, key


def test_instagram_removal_deletes_token_and_clears_journal(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, key = (
        setup_cleanup(tmp_path)
    )

    coordinator.execute(account)

    assert repository.all() == ()
    assert key not in store.secrets
    assert journal.all() == ()


def test_instagram_deletion_failure_retains_recovery_intent(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, key = (
        setup_cleanup(tmp_path)
    )
    store.fail_delete = True

    with pytest.raises(
        AccountCredentialCleanupIncompleteError
    ) as exc_info:
        coordinator.execute(account)

    assert isinstance(exc_info.value.__cause__, CredentialStorageError)
    assert repository.all() == ()
    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == (
        key,
        InstagramCredentialKeys.user_access_token(account),
    )


def test_instagram_recovery_deletes_orphaned_token(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, key = (
        setup_cleanup(tmp_path, account_exists=False)
    )
    journal.add(key)

    coordinator.recover_pending()

    assert repository.all() == ()
    assert key not in store.secrets
    assert journal.all() == ()

    coordinator.recover_pending()
    assert journal.all() == ()


def test_instagram_recovery_preserves_token_for_existing_account(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, key = (
        setup_cleanup(tmp_path)
    )
    journal.add(key)

    coordinator.recover_pending()

    assert repository.all() == (account,)
    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == ()


def test_instagram_failed_recovery_can_be_retried(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, key = (
        setup_cleanup(tmp_path, account_exists=False)
    )
    journal.add(key)
    store.fail_delete = True

    with pytest.raises(CredentialStorageError):
        coordinator.recover_pending()

    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == (key,)

    store.fail_delete = False
    coordinator.recover_pending()

    assert key not in store.secrets
    assert journal.all() == ()


def test_recovery_deletes_instagram_token_after_platform_conversion(
    tmp_path,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="Converted Account",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json",
    )
    journal.add(key)

    store = FakeCredentialStore()
    store.save(key, "old-instagram-token")

    coordinator = RemoveAccountWithCredentialCleanup(
        remove_account=RemoveAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )

    coordinator.recover_pending()

    assert repository.all() == (account,)
    assert key not in store.secrets
    assert journal.all() == ()


def test_recovery_preserves_instagram_token_if_conversion_never_completed(
    tmp_path,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(account)

    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json",
    )
    journal.add(key)

    store = FakeCredentialStore()
    store.save(key, "existing-instagram-token")

    coordinator = RemoveAccountWithCredentialCleanup(
        remove_account=RemoveAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )

    coordinator.recover_pending()

    assert repository.all() == (account,)
    assert store.secrets[key] == "existing-instagram-token"
    assert journal.all() == ()

@pytest.mark.parametrize(
    ("active_user_id", "preserve_token"),
    [
        ("123456789", True),
        (" 123456789 ", True),
        ("987654321", False),
    ],
)
def test_identity_bound_recovery_respects_active_instagram_identity(
    tmp_path,
    active_user_id: str,
    preserve_token: bool,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id=active_user_id,
            username="example_user",
        ),
    )
    repository.add(active_account)

    pending_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    coordinator.recover_pending()

    assert repository.all() == (active_account,)
    assert journal.all() == ()

    if preserve_token:
        assert store.secrets[pending_key] == "pending-token"
    else:
        assert pending_key not in store.secrets

    assert store.secrets[legacy_key] == "secret-instagram-token"


def test_identity_bound_recovery_deletes_removed_account_token(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    pending_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    coordinator.recover_pending()

    assert repository.all() == ()
    assert pending_key not in store.secrets
    assert journal.all() == ()
    assert store.secrets[legacy_key] == "secret-instagram-token"


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
    ],
)
def test_identity_bound_recovery_deletes_token_after_conversion(
    tmp_path,
    destination: PublishingDestination,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    converted_account = Account(
        name=account.name,
        destination=destination,
        id=account.id,
    )
    repository.add(converted_account)

    pending_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    coordinator.recover_pending()

    assert repository.all() == (converted_account,)
    assert pending_key not in store.secrets
    assert journal.all() == ()
    assert store.secrets[legacy_key] == "secret-instagram-token"


@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
    ],
)
def test_identity_bound_recovery_discards_token_for_invalid_configuration(
    tmp_path,
    config: InstagramAccountConfig | None,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=config,
    )
    repository.add(active_account)

    pending_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    coordinator.recover_pending()

    assert repository.all() == (active_account,)
    assert pending_key not in store.secrets
    assert store.secrets[legacy_key] == "secret-instagram-token"
    assert journal.all() == ()


def test_identity_bound_recovery_can_retry_failed_deletion(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    pending_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    store.save(pending_key, "pending-token")
    journal.add(pending_key)

    store.fail_delete = True

    with pytest.raises(CredentialStorageError):
        coordinator.recover_pending()

    assert store.secrets[pending_key] == "pending-token"
    assert journal.all() == (pending_key,)

    store.fail_delete = False
    coordinator.recover_pending()

    assert pending_key not in store.secrets
    assert journal.all() == ()
    assert store.secrets[legacy_key] == "secret-instagram-token"


def test_identity_bound_recovery_preserves_new_identity_and_deletes_old(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="example_user",
        ),
    )
    repository.add(active_account)

    old_key = (
        f"instagram:{account.id}:123456789:access_token"
    )
    new_key = InstagramCredentialKeys.identity_bound_access_token(
        active_account
    )

    store.save(old_key, "old-token")
    store.save(new_key, "new-token")

    journal.add(old_key)
    journal.add(new_key)

    coordinator.recover_pending()

    assert repository.all() == (active_account,)
    assert old_key not in store.secrets
    assert store.secrets[new_key] == "new-token"
    assert store.secrets[legacy_key] == "secret-instagram-token"
    assert journal.all() == ()

    coordinator.recover_pending()

    assert store.secrets[new_key] == "new-token"
    assert journal.all() == ()

@pytest.mark.parametrize(
    "legacy_token_exists",
    [True, False],
)
def test_instagram_removal_deletes_identity_bound_token(
    tmp_path,
    legacy_token_exists: bool,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )
    repository.add(active_account)

    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            active_account
        )
    )
    store.save(identity_key, "identity-token")

    if not legacy_token_exists:
        store.delete(legacy_key)

    coordinator.execute(active_account)

    assert repository.all() == ()
    assert store.secrets == {}
    assert journal.all() == ()


def test_instagram_removal_recovers_both_credentials_after_failure(
    tmp_path,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )
    repository.add(active_account)

    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            active_account
        )
    )
    store.save(identity_key, "identity-token")

    store.fail_delete = True

    with pytest.raises(AccountCredentialCleanupIncompleteError):
        coordinator.execute(active_account)

    assert repository.all() == ()
    assert set(journal.all()) == {
        legacy_key,
        identity_key,
        InstagramCredentialKeys.user_access_token(active_account),
    }
    assert store.secrets == {
        legacy_key: "secret-instagram-token",
        identity_key: "identity-token",
    }

    store.fail_delete = False
    coordinator.recover_pending()

    assert store.secrets == {}
    assert journal.all() == ()


def test_instagram_removal_records_all_keys_before_removing_account(
    tmp_path,
    monkeypatch,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )
    repository.add(active_account)

    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            active_account
        )
    )
    store.save(identity_key, "identity-token")

    original_remove = repository.remove

    def checked_remove(account_to_remove: Account) -> None:
        assert set(journal.all()) == {
            legacy_key,
            identity_key,
            InstagramCredentialKeys.user_access_token(active_account),
        }
        assert legacy_key in store.secrets
        assert identity_key in store.secrets

        original_remove(account_to_remove)

    monkeypatch.setattr(repository, "remove", checked_remove)

    coordinator.execute(active_account)

    assert repository.all() == ()
    assert store.secrets == {}
    assert journal.all() == ()


@pytest.mark.parametrize(
    "config",
    [
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
        InstagramAccountConfig("１２３", ""),
    ],
)
def test_instagram_removal_supports_invalid_configuration(
    tmp_path,
    config: InstagramAccountConfig,
) -> None:
    coordinator, repository, journal, store, account, legacy_key = (
        setup_cleanup(tmp_path, account_exists=False)
    )

    active_account = Account(
        name=account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=account.id,
        instagram_config=config,
    )
    repository.add(active_account)

    coordinator.execute(active_account)

    assert repository.all() == ()
    assert legacy_key not in store.secrets
    assert journal.all() == ()