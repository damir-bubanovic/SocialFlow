"""MainContent credentials tests."""

import pytest
from unittest.mock import Mock
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.save_facebook_credentials import (
    SaveFacebookCredentials,
)
from socialflow.modules.accounts.services.get_facebook_credentials import (
    GetFacebookCredentials,
)
from socialflow.modules.accounts.services.delete_facebook_credentials import (
    DeleteFacebookCredentials,
)
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.controllers.facebook_page_discovery_controller import (
    FacebookPageDiscoveryController,
)
from socialflow.modules.facebook.services.facebook_page_discovery_service import (
    FacebookPageDiscoveryService,
)
from socialflow.modules.facebook.api.facebook_graph_client import (
    FacebookGraphClient,
)
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.modules.instagram.api.instagram_graph_client import (
    InstagramGraphClient,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)
from socialflow.modules.accounts.controllers.instagram_verification_controller import (
    InstagramVerificationController,
)
from socialflow.modules.accounts.controllers.facebook_verification_controller import (
    FacebookVerificationController,
)
from socialflow.ui.main_content import MainContent
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.json_account_repository import (
    JsonAccountRepository,
)
from socialflow.modules.wordpress.auth.wordpress_connection_verifier import (
    WordPressConnectionVerifier,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import data_directory
from socialflow.modules.accounts.repositories.json_pending_credential_cleanup_repository import (
    JsonPendingCredentialCleanupRepository,
)
from socialflow.modules.accounts.models.account_id import AccountId
from uuid import uuid4
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
)
from socialflow.modules.accounts.controllers.instagram_account_discovery_controller import (
    InstagramAccountDiscoveryController,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


def test_main_content_wires_facebook_connection_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    verifier = content.facebook_connection_verifier

    assert isinstance(
        verifier,
        FacebookConnectionVerifier,
    )

    controller = (
        content.accounts_page._facebook_verification_controller
    )

    assert isinstance(
        controller,
        FacebookVerificationController,
    )
    assert controller._verifier is verifier
    assert isinstance(
        verifier._graph_client,
        FacebookGraphClient,
    )
    assert not controller.is_running


def test_main_content_wires_instagram_connection_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    verifier = content.instagram_connection_verifier

    assert isinstance(
        verifier,
        InstagramConnectionVerifier,
    )

    controller = (
        content.accounts_page._instagram_verification_controller
    )

    assert isinstance(
        controller,
        InstagramVerificationController,
    )
    assert controller._verifier is verifier
    assert isinstance(
        verifier._graph_client,
        InstagramGraphClient,
    )


def test_main_content_instagram_verifier_uses_shared_credential_store(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    instagram_verifier = content.instagram_connection_verifier
    facebook_verifier = content.facebook_connection_verifier

    assert (
        instagram_verifier._credential_store
        is facebook_verifier._credential_store
    )


def test_main_content_wires_instagram_credential_services(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    assert isinstance(
        page._save_instagram_credentials,
        SaveInstagramCredentials,
    )
    assert isinstance(
        page._get_instagram_credentials,
        GetInstagramCredentials,
    )
    assert isinstance(
        page._delete_instagram_credentials,
        DeleteInstagramCredentials,
    )


def test_main_content_instagram_credential_storage_is_guarded(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    save_service = page._save_instagram_credentials
    get_service = page._get_instagram_credentials
    delete_service = page._delete_instagram_credentials

    assert save_service is not None
    assert get_service is not None
    assert delete_service is not None

    # Saving uses the guarded store, while reads and deletes
    # share the original keyring with the connection verifier.
    assert (
        get_service._credential_store
        is content.instagram_connection_verifier._credential_store
    )
    assert (
        delete_service._credential_store
        is get_service._credential_store
    )

    guarded_store = save_service._credential_store
    assert (
        guarded_store._credential_store
        is get_service._credential_store
    )


def test_main_content_wires_facebook_account_services(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    accounts_page = content.accounts_page

    assert isinstance(
        accounts_page._save_facebook_credentials,
        SaveFacebookCredentials,
    )
    assert isinstance(
        accounts_page._get_facebook_credentials,
        GetFacebookCredentials,
    )
    assert isinstance(
        accounts_page._delete_facebook_credentials,
        DeleteFacebookCredentials,
    )

    controller = accounts_page._facebook_discovery_controller

    assert isinstance(
        controller,
        FacebookPageDiscoveryController,
    )
    assert isinstance(
        controller._discovery_service,
        FacebookPageDiscoveryService,
    )
    assert isinstance(
        controller._discovery_service._client,
        FacebookGraphClient,
    )


def test_main_content_initializes_wordpress_verifier(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.wordpress_connection_verifier,
        WordPressConnectionVerifier,
    )


# qtbot ensures QApplication exists before MainContent constructs widgets.
def test_main_content_does_not_recover_when_accounts_file_is_missing(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    assert not paths.accounts_file.exists()

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file
    )
    journal.add(key)

    deleted_keys = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(
        OSError,
        match="Account storage is missing",
    ):
        MainContent()

    assert deleted_keys == []
    assert journal.all() == (key,)


def test_main_content_recovers_orphaned_facebook_credentials_on_startup(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    # Existing account storage is required for safe recovery.
    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == [key]
    assert journal.all() == ()


def test_main_content_recovers_orphaned_instagram_credentials_on_startup(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text("[]", encoding="utf-8")

    account_id = AccountId(uuid4())
    key = f"instagram:{account_id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == [key]
    assert journal.all() == ()


def test_main_content_preserves_pending_instagram_cleanup_on_failure(
    qtbot,
    monkeypatch,
) -> None:
    # Ensure QApplication exists before constructing MainContent.
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text("[]", encoding="utf-8")

    account_id = AccountId(uuid4())
    key = f"instagram:{account_id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def fail_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)
        raise OSError("Simulated keyring deletion failure")

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        fail_delete,
    )

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely delete account credentials",
    ):
        MainContent()

    assert deleted_keys == [key]
    assert journal.all() == (key,)


def test_main_content_preserves_instagram_token_for_existing_account(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == []
    assert account_repository.all() == (account,)
    assert journal.all() == ()


def test_main_content_recovers_instagram_token_after_conversion_to_facebook(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    # The account still exists, but its destination has changed.
    account = Account(
        name="Converted Facebook Account",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    # A crash occurred after updating account metadata but before
    # deleting the obsolete Instagram token.
    key = f"instagram:{account.id}:access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    # Recovery must check both account ID and destination.
    assert deleted_keys == [key]

    # Account metadata must remain unchanged.
    assert account_repository.all() == (account,)

    # Completed cleanup must be removed from the journal.
    assert journal.all() == ()


def test_main_content_preserves_pending_cleanup_when_keyring_delete_fails(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def fail_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)
        raise OSError("Simulated keyring deletion failure")

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        fail_delete,
    )

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely delete account credentials",
    ):
        MainContent()

    assert deleted_keys == [key]
    assert journal.all() == (key,)


def test_main_content_preserves_credentials_when_account_storage_is_corrupt(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    account_id = AccountId(uuid4())
    key = f"facebook:{account_id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(AccountStorageError):
        MainContent()

    assert deleted_keys == []
    assert journal.all() == (key,)


def test_main_content_does_not_delete_credentials_when_cleanup_journal_is_corrupt(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    paths.accounts_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    paths.pending_credential_cleanup_file.write_text(
        "{invalid json",
        encoding="utf-8",
    )

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    with pytest.raises(ValueError):
        MainContent()

    assert deleted_keys == []
    assert (
        paths.pending_credential_cleanup_file.read_text(
            encoding="utf-8",
        )
        == "{invalid json"
    )


def test_main_content_preserves_credentials_for_existing_account(
    qtbot,
    monkeypatch,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )

    account_repository = JsonAccountRepository(
        paths.accounts_file,
    )
    account_repository.add(account)

    key = f"facebook:{account.id}:page_access_token"

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )
    journal.add(key)

    deleted_keys: list[str] = []

    def record_delete(_store, credential_key: str) -> None:
        deleted_keys.append(credential_key)

    monkeypatch.setattr(
        "socialflow.infrastructure.credentials.keyring_credential_store."
        "KeyringCredentialStore.delete",
        record_delete,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert deleted_keys == []
    assert account_repository.all() == (account,)
    assert journal.all() == ()


def test_main_content_wires_instagram_conversion_cleanup(qtbot) -> None:
    from socialflow.modules.accounts.services.update_account_with_credential_cleanup import (
        UpdateAccountWithCredentialCleanup,
    )

    content = MainContent()
    qtbot.addWidget(content)

    assert isinstance(
        content.accounts_page._update_account_with_credential_cleanup,
        UpdateAccountWithCredentialCleanup,
    )


@pytest.mark.parametrize(
    "existing_identity_token",
    [None, "existing-identity-token"],
)
@pytest.mark.parametrize(
    "pending_cleanup",
    [True, False],
)
def test_main_content_migrates_instagram_credentials_on_startup(
    qtbot,
    monkeypatch,
    existing_identity_token,
    pending_cleanup: bool,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    journal = JsonPendingCredentialCleanupRepository(
        paths.pending_credential_cleanup_file,
    )

    secrets = {
        legacy_key: "legacy-token",
    }

    if existing_identity_token is not None:
        secrets[identity_key] = existing_identity_token

    if pending_cleanup:
        journal.add(legacy_key)

    def get_secret(_store, key: str):
        assert journal.all() == ()
        return secrets.get(key)

    def save_secret(_store, key: str, secret: str) -> None:
        assert journal.all() == ()
        secrets[key] = secret

    def delete_secret(_store, key: str) -> None:
        secrets.pop(key, None)

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", get_secret)
    monkeypatch.setattr(f"{store_path}.save", save_secret)
    monkeypatch.setattr(f"{store_path}.delete", delete_secret)

    content = MainContent()
    qtbot.addWidget(content)

    expected_token = existing_identity_token or "legacy-token"

    assert secrets == {
        identity_key: expected_token,
    }
    assert repository.all() == (account,)
    assert journal.all() == ()

    # Repeated startup must preserve the migrated credential.
    second_content = MainContent()
    qtbot.addWidget(second_content)

    assert secrets == {
        identity_key: expected_token,
    }
    assert repository.all() == (account,)


@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("", ""),
        InstagramAccountConfig("me", ""),
    ],
)
def test_main_content_skips_incomplete_instagram_migration(
    qtbot,
    monkeypatch,
    config,
) -> None:
    paths = AppPaths(data_directory())

    account = Account(
        name="Incomplete Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=config,
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    credential_get = Mock(return_value="legacy-token")
    credential_save = Mock()
    credential_delete = Mock()

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", credential_get)
    monkeypatch.setattr(f"{store_path}.save", credential_save)
    monkeypatch.setattr(f"{store_path}.delete", credential_delete)

    content = MainContent()
    qtbot.addWidget(content)

    credential_get.assert_not_called()
    credential_save.assert_not_called()
    credential_delete.assert_not_called()

    assert repository.all() == (account,)


def test_main_content_aborts_startup_when_instagram_migration_fails(
    qtbot,
    monkeypatch,
) -> None:
    assert qtbot is not None

    paths = AppPaths(data_directory())

    account = Account(
        name="Existing Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )

    repository = JsonAccountRepository(paths.accounts_file)
    repository.add(account)

    legacy_key = InstagramCredentialKeys.access_token(account)
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(account)
    )

    secrets = {
        legacy_key: "legacy-token",
    }

    def get_secret(_store, key: str):
        return secrets.get(key)

    def fail_save(_store, key: str, secret: str) -> None:
        assert key == identity_key
        assert secret == "legacy-token"
        raise OSError("Simulated keyring save failure")

    credential_delete = Mock()

    store_path = (
        "socialflow.infrastructure.credentials."
        "keyring_credential_store.KeyringCredentialStore"
    )

    monkeypatch.setattr(f"{store_path}.get", get_secret)
    monkeypatch.setattr(f"{store_path}.save", fail_save)
    monkeypatch.setattr(f"{store_path}.delete", credential_delete)

    with pytest.raises(
        CredentialStorageError,
        match="Could not securely migrate Instagram credentials",
    ):
        MainContent()

    credential_delete.assert_not_called()

    assert secrets == {
        legacy_key: "legacy-token",
    }
    assert repository.all() == (account,)

def test_main_content_wires_instagram_discovery(qtbot) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    controller = (
        content.accounts_page._instagram_discovery_controller
    )

    assert isinstance(
        controller,
        InstagramAccountDiscoveryController,
    )

    assert isinstance(
        controller._discovery_service,
        InstagramAccountDiscoveryService,
    )

    assert (
        controller._discovery_service._client
        is content.instagram_connection_verifier._graph_client
    )

    assert not controller.is_running