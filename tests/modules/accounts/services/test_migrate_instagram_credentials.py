from unittest.mock import Mock, call

import pytest

from socialflow.application.credentials.credential_store import (
    CredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.migrate_instagram_credentials import (
    MigrateInstagramCredentials,
)


def make_account() -> Account:
    return Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )


def test_migration_copies_token_before_deleting_legacy_key() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = InstagramCredentialKeys.identity_bound_access_token(
        account
    )

    store.get.side_effect = {
        legacy_key: "legacy-token",
        identity_key: None,
    }.get

    MigrateInstagramCredentials(store).execute(account)

    assert store.method_calls == [
        call.get(legacy_key),
        call.get(identity_key),
        call.save(key=identity_key, secret="legacy-token"),
        call.delete(legacy_key),
    ]


def test_migration_does_not_overwrite_identity_bound_token() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = InstagramCredentialKeys.identity_bound_access_token(
        account
    )

    store.get.side_effect = {
        legacy_key: "legacy-token",
        identity_key: "current-token",
    }.get

    MigrateInstagramCredentials(store).execute(account)

    store.save.assert_not_called()
    store.delete.assert_called_once_with(legacy_key)


def test_migration_without_legacy_token_is_no_op() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)
    store.get.return_value = None

    MigrateInstagramCredentials(store).execute(account)

    store.get.assert_called_once_with(
        InstagramCredentialKeys.access_token(account)
    )
    store.save.assert_not_called()
    store.delete.assert_not_called()


def test_migration_preserves_legacy_token_when_save_fails() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = InstagramCredentialKeys.identity_bound_access_token(
        account
    )

    store.get.side_effect = {
        legacy_key: "legacy-token",
        identity_key: None,
    }.get

    store.save.side_effect = RuntimeError(
        "Simulated storage failure"
    )

    with pytest.raises(CredentialStorageError):
        MigrateInstagramCredentials(store).execute(account)

    store.delete.assert_not_called()


def test_migration_reports_legacy_deletion_failure() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = InstagramCredentialKeys.identity_bound_access_token(
        account
    )

    store.get.side_effect = {
        legacy_key: "legacy-token",
        identity_key: None,
    }.get

    store.delete.side_effect = RuntimeError(
        "Simulated deletion failure"
    )

    with pytest.raises(CredentialStorageError):
        MigrateInstagramCredentials(store).execute(account)

    store.save.assert_called_once_with(
        key=identity_key,
        secret="legacy-token",
    )
    store.delete.assert_called_once_with(legacy_key)


def test_migration_reports_retrieval_failure() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    store.get.side_effect = RuntimeError(
        "Simulated retrieval failure"
    )

    with pytest.raises(CredentialStorageError):
        MigrateInstagramCredentials(store).execute(account)

    store.save.assert_not_called()
    store.delete.assert_not_called()


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
    ],
)
def test_migration_ignores_other_platforms(
    destination: PublishingDestination,
) -> None:
    account = Account(
        name="Other Account",
        destination=destination,
    )
    store = Mock(spec=CredentialStore)

    MigrateInstagramCredentials(store).execute(account)

    assert store.method_calls == []


@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
        InstagramAccountConfig("123:456", ""),
    ],
)
def test_migration_preserves_credentials_for_invalid_configuration(
    config: InstagramAccountConfig | None,
) -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=config,
    )
    store = Mock(spec=CredentialStore)

    MigrateInstagramCredentials(store).execute(account)

    assert store.method_calls == []


def test_migration_can_be_repeated_safely() -> None:
    account = make_account()
    store = Mock(spec=CredentialStore)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = InstagramCredentialKeys.identity_bound_access_token(
        account
    )

    secrets = {
        legacy_key: "legacy-token",
    }

    def save(key: str, secret: str) -> None:
        secrets[key] = secret

    def delete(key: str) -> None:
        secrets.pop(key, None)

    store.get.side_effect = secrets.get
    store.save.side_effect = save
    store.delete.side_effect = delete

    service = MigrateInstagramCredentials(store)

    service.execute(account)
    service.execute(account)

    assert secrets == {
        identity_key: "legacy-token",
    }

    store.save.assert_called_once_with(
        key=identity_key,
        secret="legacy-token",
    )
    store.delete.assert_called_once_with(legacy_key)