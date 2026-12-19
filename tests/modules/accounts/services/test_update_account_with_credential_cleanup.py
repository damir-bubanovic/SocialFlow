
import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.remove_account_with_credential_cleanup import (
    RemoveAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.update_account_with_credential_cleanup import (
    AccountConversionCleanupIncompleteError,
    UpdateAccountWithCredentialCleanup,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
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
            raise OSError("Simulated keyring failure")
        self.secrets.pop(key, None)


def setup_conversion(tmp_path):
    repository = InMemoryAccountRepository()
    current = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )
    repository.add(current)

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json",
    )
    store = FakeCredentialStore()
    key = f"instagram:{current.id}:access_token"
    store.save(key, "secret-instagram-token")

    service = UpdateAccountWithCredentialCleanup(
        update_account=UpdateAccount(repository),
        cleanup_repository=journal,
        credential_store=store,
        account_repository=repository,
    )
    recovery = RemoveAccountWithCredentialCleanup(
        remove_account=RemoveAccount(repository),
        account_repository=repository,
        cleanup_repository=journal,
        credential_store=store,
    )
    return repository, current, journal, store, key, service, recovery


def test_successful_conversion_removes_old_token(tmp_path) -> None:
    repository, current, journal, store, key, service, _ = (
        setup_conversion(tmp_path)
    )

    service.execute(
        current,
        Account(
            name="Converted Account",
            destination=PublishingDestination.FACEBOOK,
        ),
    )

    assert repository.all()[0].destination == PublishingDestination.FACEBOOK
    assert key not in store.secrets
    assert journal.all() == ()


def test_failed_account_update_preserves_token(
    tmp_path,
    monkeypatch,
) -> None:
    repository, current, journal, store, key, service, recovery = (
        setup_conversion(tmp_path)
    )

    def fail_update(_current, _updated) -> None:
        raise OSError("Simulated account update failure")

    monkeypatch.setattr(repository, "update", fail_update)

    with pytest.raises(OSError, match="Simulated account update failure"):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    assert repository.all() == (current,)
    assert store.secrets[key] == "secret-instagram-token"

    recovery.recover_pending()

    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == ()


def test_failed_update_clears_journal_when_instagram_account_is_unchanged(
    tmp_path,
    monkeypatch,
) -> None:
    repository, current, journal, store, key, service, _recovery = (
        setup_conversion(tmp_path)
    )

    def fail_update(_current, _updated) -> None:
        raise OSError("Simulated account update failure")

    monkeypatch.setattr(repository, "update", fail_update)

    with pytest.raises(
        OSError,
        match="Simulated account update failure",
    ):
        service.execute(
            current,
            Account(
                name="Converted Facebook Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    # The account was not converted.
    assert repository.all() == (current,)

    # The original Instagram token must remain intact.
    assert store.secrets[key] == "secret-instagram-token"

    # No cleanup remains necessary for an unchanged Instagram account.
    assert journal.all() == ()


def test_failed_update_preserves_journal_when_account_state_is_uncertain(
    tmp_path,
    monkeypatch,
) -> None:
    repository, current, journal, store, key, service, _recovery = (
        setup_conversion(tmp_path)
    )

    def fail_update(_current, _updated) -> None:
        raise OSError("Simulated account update failure")

    original_all = repository.all
    read_count = 0

    def fail_second_read():
        nonlocal read_count
        read_count += 1

        if read_count >= 2:
            raise OSError("Simulated account repository read failure")

        return original_all()

    monkeypatch.setattr(repository, "update", fail_update)
    monkeypatch.setattr(repository, "all", fail_second_read)

    with pytest.raises(
        OSError,
        match="Simulated account update failure",
    ):
        service.execute(
            current,
            Account(
                name="Converted Facebook Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    # An uncertain account state must never trigger token deletion.
    assert store.secrets[key] == "secret-instagram-token"

    # Recovery must retain the opportunity to resolve the operation.
    assert journal.all() == (
        key,
        InstagramCredentialKeys.user_access_token(current),
    )


def test_failed_token_deletion_is_recovered(
    tmp_path,
) -> None:
    repository, current, journal, store, key, service, recovery = (
        setup_conversion(tmp_path)
    )

    store.fail_delete = True

    with pytest.raises(AccountConversionCleanupIncompleteError):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.WORDPRESS,
            ),
        )

    assert repository.all()[0].destination == PublishingDestination.WORDPRESS
    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == (
        key,
        InstagramCredentialKeys.user_access_token(current),
    )

    store.fail_delete = False
    recovery.recover_pending()

    assert key not in store.secrets
    assert journal.all() == ()


def test_journal_failure_prevents_conversion(
    tmp_path,
    monkeypatch,
) -> None:
    repository, current, journal, store, key, service, _ = (
        setup_conversion(tmp_path)
    )

    def fail_add(_key: str) -> None:
        raise OSError("Simulated journal failure")

    monkeypatch.setattr(journal, "add", fail_add)

    with pytest.raises(OSError, match="Simulated journal failure"):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    assert repository.all() == (current,)
    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == ()


def test_regular_instagram_update_does_not_delete_token(tmp_path) -> None:
    repository, current, journal, store, key, service, _ = (
        setup_conversion(tmp_path)
    )

    service.execute(
        current,
        Account(
            name="Renamed Instagram Account",
            destination=PublishingDestination.INSTAGRAM,
        ),
    )

    assert repository.all()[0].name == "Renamed Instagram Account"
    assert store.secrets[key] == "secret-instagram-token"
    assert journal.all() == ()

def setup_identity_conversion(tmp_path):
    repository, current, journal, store, legacy_key, service, recovery = (
        setup_conversion(tmp_path)
    )

    active_account = Account(
        name=current.name,
        destination=PublishingDestination.INSTAGRAM,
        id=current.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )
    repository.update(current, active_account)

    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            active_account
        )
    )
    store.save(identity_key, "identity-token")

    return (
        repository,
        active_account,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        recovery,
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.WORDPRESS,
    ],
)
@pytest.mark.parametrize(
    "legacy_token_exists",
    [True, False],
)
def test_conversion_removes_identity_bound_credentials(
    tmp_path,
    destination: PublishingDestination,
    legacy_token_exists: bool,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        _,
    ) = setup_identity_conversion(tmp_path)

    if not legacy_token_exists:
        store.delete(legacy_key)

    service.execute(
        current,
        Account(
            name="Converted Account",
            destination=destination,
        ),
    )

    assert repository.all()[0].destination == destination
    assert repository.all()[0].id == current.id
    assert legacy_key not in store.secrets
    assert identity_key not in store.secrets
    assert journal.all() == ()


def test_conversion_recovers_both_credentials_after_failure(
    tmp_path,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        recovery,
    ) = setup_identity_conversion(tmp_path)

    store.fail_delete = True

    with pytest.raises(AccountConversionCleanupIncompleteError):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    assert (
        repository.all()[0].destination
        == PublishingDestination.FACEBOOK
    )
    assert set(journal.all()) == {
        legacy_key,
        identity_key,
        InstagramCredentialKeys.user_access_token(current),
    }
    assert store.secrets == {
        legacy_key: "secret-instagram-token",
        identity_key: "identity-token",
    }

    store.fail_delete = False
    recovery.recover_pending()

    assert store.secrets == {}
    assert journal.all() == ()


def test_conversion_records_both_keys_before_metadata_update(
    tmp_path,
    monkeypatch,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        _,
    ) = setup_identity_conversion(tmp_path)

    original_update = repository.update

    def checked_update(old: Account, new: Account) -> None:
        assert set(journal.all()) == {
            legacy_key,
            identity_key,
            InstagramCredentialKeys.user_access_token(current),
        }
        assert legacy_key in store.secrets
        assert identity_key in store.secrets

        original_update(old, new)

    monkeypatch.setattr(repository, "update", checked_update)

    service.execute(
        current,
        Account(
            name="Converted Account",
            destination=PublishingDestination.WORDPRESS,
        ),
    )

    assert store.secrets == {}
    assert journal.all() == ()


def test_conversion_update_failure_preserves_both_credentials(
    tmp_path,
    monkeypatch,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        recovery,
    ) = setup_identity_conversion(tmp_path)

    def fail_update(_current, _updated) -> None:
        raise OSError("Simulated account update failure")

    monkeypatch.setattr(repository, "update", fail_update)

    with pytest.raises(
        OSError,
        match="Simulated account update failure",
    ):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.FACEBOOK,
            ),
        )

    assert repository.all() == (current,)
    assert store.secrets == {
        legacy_key: "secret-instagram-token",
        identity_key: "identity-token",
    }
    assert journal.all() == ()

    recovery.recover_pending()

    assert store.secrets == {
        legacy_key: "secret-instagram-token",
        identity_key: "identity-token",
    }


def test_conversion_failure_after_metadata_write_is_recoverable(
    tmp_path,
    monkeypatch,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        legacy_key,
        identity_key,
        service,
        recovery,
    ) = setup_identity_conversion(tmp_path)

    original_update = repository.update

    def update_then_fail(old: Account, new: Account) -> None:
        original_update(old, new)
        raise OSError("Simulated post-persistence failure")

    monkeypatch.setattr(repository, "update", update_then_fail)

    with pytest.raises(
        OSError,
        match="Simulated post-persistence failure",
    ):
        service.execute(
            current,
            Account(
                name="Converted Account",
                destination=PublishingDestination.WORDPRESS,
            ),
        )

    assert (
        repository.all()[0].destination
        == PublishingDestination.WORDPRESS
    )
    assert set(journal.all()) == {
        legacy_key,
        identity_key,
        InstagramCredentialKeys.user_access_token(current),
    }
    assert store.secrets == {
        legacy_key: "secret-instagram-token",
        identity_key: "identity-token",
    }

    recovery.recover_pending()

    assert store.secrets == {}
    assert journal.all() == ()

@pytest.fixture
def facebook_conversion(tmp_path):
    repository = InMemoryAccountRepository()

    current = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    repository.add(current)

    journal = JsonPendingCredentialCleanupRepository(
        tmp_path / "pending_credential_cleanup.json"
    )

    store = FakeCredentialStore()

    page_key = FacebookCredentialKeys.page_access_token(
        current
    )

    user_key = FacebookCredentialKeys.user_access_token(
        current
    )

    store.save(page_key, "secret-page-token")
    store.save(user_key, "secret-user-token")

    service = UpdateAccountWithCredentialCleanup(
        update_account=UpdateAccount(repository),
        cleanup_repository=journal,
        credential_store=store,
        account_repository=repository,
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
        journal,
        store,
        page_key,
        user_key,
        service,
        recovery,
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_facebook_conversion_removes_both_tokens(
    facebook_conversion,
    destination,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        page_key,
        user_key,
        service,
        _recovery,
    ) = facebook_conversion

    updated = Account(
        name="Converted Account",
        destination=destination,
    )

    service.execute(current, updated)

    persisted = repository.all()[0]

    assert persisted.id == current.id
    assert persisted.destination == destination
    assert page_key not in store.secrets
    assert user_key not in store.secrets
    assert journal.all() == ()


@pytest.mark.parametrize(
    "metadata_persisted",
    [False, True],
)
def test_failed_facebook_conversion_recovers_safely(
    facebook_conversion,
    metadata_persisted,
    monkeypatch,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        page_key,
        user_key,
        service,
        recovery,
    ) = facebook_conversion

    original_update = repository.update

    def fail_update(old, new) -> None:
        if metadata_persisted:
            original_update(old, new)

        raise OSError("Simulated account update failure")

    updated = Account(
        name="Converted Account",
        destination=PublishingDestination.WORDPRESS,
    )

    with monkeypatch.context() as context:
        context.setattr(
            repository,
            "update",
            fail_update,
        )

        with pytest.raises(OSError):
            service.execute(current, updated)

    assert store.secrets[page_key] == "secret-page-token"
    assert store.secrets[user_key] == "secret-user-token"

    if metadata_persisted:
        assert journal.all() == (page_key, user_key)
    else:
        assert journal.all() == ()

    recovery.recover_pending()

    if metadata_persisted:
        assert page_key not in store.secrets
        assert user_key not in store.secrets
    else:
        assert store.secrets[page_key] == "secret-page-token"
        assert store.secrets[user_key] == "secret-user-token"

    assert journal.all() == ()


def test_failed_facebook_user_token_cleanup_is_recoverable(
    facebook_conversion,
    monkeypatch,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        page_key,
        user_key,
        service,
        recovery,
    ) = facebook_conversion

    original_delete = store.delete

    def fail_user_token_delete(key: str) -> None:
        if key == user_key:
            raise OSError("Simulated User token cleanup failure")

        original_delete(key)

    updated = Account(
        name="Converted Account",
        destination=PublishingDestination.WORDPRESS,
    )

    with monkeypatch.context() as context:
        context.setattr(
            store,
            "delete",
            fail_user_token_delete,
        )

        with pytest.raises(
            AccountConversionCleanupIncompleteError
        ):
            service.execute(current, updated)

    assert repository.all()[0].destination == (
        PublishingDestination.WORDPRESS
    )

    assert page_key not in store.secrets
    assert store.secrets[user_key] == "secret-user-token"
    assert journal.all() == (user_key,)

    recovery.recover_pending()

    assert store.secrets == {}
    assert journal.all() == ()


def test_regular_facebook_update_preserves_both_tokens(
    facebook_conversion,
) -> None:
    (
        repository,
        current,
        journal,
        store,
        page_key,
        user_key,
        service,
        _recovery,
    ) = facebook_conversion

    updated = Account(
        name="Renamed Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    service.execute(current, updated)

    assert repository.all()[0].name == "Renamed Facebook Page"
    assert store.secrets[page_key] == "secret-page-token"
    assert store.secrets[user_key] == "secret-user-token"
    assert journal.all() == ()