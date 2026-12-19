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
from socialflow.modules.accounts.services.save_instagram_credentials import (
    SaveInstagramCredentials,
)
from socialflow.modules.accounts.services.get_instagram_credentials import (
    GetInstagramCredentials,
)
from socialflow.modules.accounts.services.delete_instagram_credentials import (
    DeleteInstagramCredentials,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)


class FakeCredentialStore(CredentialStore):
    def __init__(self) -> None:
        self.secrets: dict[str, str] = {}
        self.fail_operation: str | None = None

    def save(self, key: str, secret: str) -> None:
        if self.fail_operation == "save":
            raise RuntimeError("Simulated storage failure")
        self.secrets[key] = secret

    def get(self, key: str) -> str | None:
        if self.fail_operation == "get":
            raise RuntimeError("Simulated retrieval failure")
        return self.secrets.get(key)

    def delete(self, key: str) -> None:
        if self.fail_operation == "delete":
            raise RuntimeError("Simulated deletion failure")
        self.secrets.pop(key, None)


@pytest.fixture
def instagram_account() -> Account:
    return Account(
        name="Instagram Test Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="example_user",
        ),
    )


@pytest.fixture
def store() -> FakeCredentialStore:
    return FakeCredentialStore()


def test_instagram_credential_key_uses_account_uuid_and_identity(
    instagram_account: Account,
) -> None:
    assert InstagramCredentialKeys.identity_bound_access_token(
        instagram_account
    ) == f"instagram:{instagram_account.id}:123456789:access_token"


def test_instagram_keys_are_stable_and_unique() -> None:
    first = Account(
        name="First Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="first_user",
        ),
    )
    second = Account(
        name="Second Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="second_user",
        ),
    )

    assert InstagramCredentialKeys.identity_bound_access_token(
        first
    ) == InstagramCredentialKeys.identity_bound_access_token(first)

    assert InstagramCredentialKeys.identity_bound_access_token(
        first
    ) != InstagramCredentialKeys.identity_bound_access_token(second)


def test_save_and_retrieve_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    assert SaveInstagramCredentials(store).execute(
        instagram_account, "test-token"
    ) is True

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) == "test-token"


def test_token_is_trimmed_before_storage(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    SaveInstagramCredentials(store).execute(
        instagram_account, "  test-token  "
    )

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) == "test-token"


def test_blank_token_preserves_existing_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    service = SaveInstagramCredentials(store)
    service.execute(instagram_account, "original-token")

    assert service.execute(instagram_account, "   ") is False

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) == "original-token"


def test_missing_token_returns_none(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) is None


def test_delete_existing_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    SaveInstagramCredentials(store).execute(
        instagram_account, "test-token"
    )

    DeleteInstagramCredentials(store).execute(instagram_account)

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) is None


def test_delete_missing_token_is_safe(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    DeleteInstagramCredentials(store).execute(instagram_account)

    assert store.secrets == {}


@pytest.mark.parametrize(
    "service_name",
    ["save", "get", "delete"],
)
def test_services_reject_non_instagram_accounts(
    service_name: str,
    store: FakeCredentialStore,
) -> None:
    account = Account(
        name="WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    with pytest.raises(ValueError):
        if service_name == "save":
            SaveInstagramCredentials(store).execute(
                account, "test-token"
            )
        elif service_name == "get":
            GetInstagramCredentials(store).execute(account)
        else:
            DeleteInstagramCredentials(store).execute(account)

    assert store.secrets == {}


@pytest.mark.parametrize(
    "operation",
    ["save", "get", "delete"],
)
def test_storage_failures_are_wrapped(
    operation: str,
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    store.fail_operation = operation

    with pytest.raises(CredentialStorageError) as exc_info:
        if operation == "save":
            SaveInstagramCredentials(store).execute(
                instagram_account, "test-token"
            )
        elif operation == "get":
            GetInstagramCredentials(store).execute(
                instagram_account
            )
        else:
            DeleteInstagramCredentials(store).execute(
                instagram_account
            )

    assert isinstance(exc_info.value.__cause__, RuntimeError)
    assert "test-token" not in str(exc_info.value)


def test_instagram_credentials_are_isolated_from_other_platforms(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    facebook_account = Account(
        name="Facebook Page",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress_account = Account(
        name="WordPress Site",
        destination=PublishingDestination.WORDPRESS,
    )

    facebook_key = FacebookCredentialKeys.page_access_token(
        facebook_account
    )
    wordpress_key = WordPressCredentialKeys.application_password(
        wordpress_account
    )

    store.save(facebook_key, "facebook-token")
    store.save(wordpress_key, "wordpress-password")

    SaveInstagramCredentials(store).execute(
        instagram_account, "instagram-token"
    )

    assert len(store.secrets) == 3

    DeleteInstagramCredentials(store).execute(instagram_account)

    assert store.get(facebook_key) == "facebook-token"
    assert store.get(wordpress_key) == "wordpress-password"
    assert len(store.secrets) == 2


def test_multiple_instagram_accounts_have_independent_tokens(
    store: FakeCredentialStore,
) -> None:
    first = Account(
        name="First Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="first_user",
        ),
    )
    second = Account(
        name="Second Instagram",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="second_user",
        ),
    )

    save = SaveInstagramCredentials(store)
    get = GetInstagramCredentials(store)

    save.execute(first, "first-token")
    save.execute(second, "second-token")

    assert get.execute(first) == "first-token"
    assert get.execute(second) == "second-token"

    DeleteInstagramCredentials(store).execute(first)

    assert get.execute(first) is None
    assert get.execute(second) == "second-token"


def test_save_uses_identity_bound_key(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            instagram_account
        )
    )

    SaveInstagramCredentials(store).execute(
        instagram_account,
        "test-token",
    )

    assert store.secrets == {
        identity_key: "test-token",
    }


def test_get_uses_identity_bound_key(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            instagram_account
        )
    )

    store.save(identity_key, "identity-token")

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) == "identity-token"


def test_get_does_not_fall_back_to_legacy_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    legacy_key = InstagramCredentialKeys.access_token(
        instagram_account
    )

    store.save(legacy_key, "legacy-token")

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) is None

    assert store.secrets == {
        legacy_key: "legacy-token",
    }


def test_get_prefers_identity_bound_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    legacy_key = InstagramCredentialKeys.access_token(
        instagram_account
    )
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            instagram_account
        )
    )

    store.save(legacy_key, "legacy-token")
    store.save(identity_key, "identity-token")

    assert GetInstagramCredentials(store).execute(
        instagram_account
    ) == "identity-token"


def test_delete_removes_only_identity_bound_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    legacy_key = InstagramCredentialKeys.access_token(
        instagram_account
    )
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            instagram_account
        )
    )

    store.save(legacy_key, "legacy-token")
    store.save(identity_key, "identity-token")

    DeleteInstagramCredentials(store).execute(
        instagram_account
    )

    assert store.secrets == {
        legacy_key: "legacy-token",
    }


def test_save_does_not_overwrite_legacy_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    legacy_key = InstagramCredentialKeys.access_token(
        instagram_account
    )
    identity_key = (
        InstagramCredentialKeys.identity_bound_access_token(
            instagram_account
        )
    )

    store.save(legacy_key, "legacy-token")

    SaveInstagramCredentials(store).execute(
        instagram_account,
        "replacement-token",
    )

    assert store.secrets == {
        legacy_key: "legacy-token",
        identity_key: "replacement-token",
    }


@pytest.mark.parametrize(
    "operation",
    ["save", "get", "delete"],
)
@pytest.mark.parametrize(
    "user_id",
    [None, "", "me", "123:456", "１２３"],
)
def test_credential_services_reject_incomplete_identity(
    store: FakeCredentialStore,
    operation: str,
    user_id: str | None,
) -> None:
    account = Account(
        name="Incomplete Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=(
            InstagramAccountConfig(
                instagram_user_id=user_id,
                username="example_user",
            )
            if user_id is not None
            else None
        ),
    )

    legacy_key = InstagramCredentialKeys.access_token(account)
    store.save(legacy_key, "legacy-token")

    with pytest.raises(
        ValueError,
        match="configuration is incomplete",
    ):
        if operation == "save":
            SaveInstagramCredentials(store).execute(
                account,
                "replacement-token",
            )
        elif operation == "get":
            GetInstagramCredentials(store).execute(account)
        else:
            DeleteInstagramCredentials(store).execute(account)

    assert store.secrets == {
        legacy_key: "legacy-token",
    }


def test_credentials_are_isolated_after_identity_change(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    replacement = Account(
        name=instagram_account.name,
        destination=PublishingDestination.INSTAGRAM,
        id=instagram_account.id,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="replacement_user",
        ),
    )

    save = SaveInstagramCredentials(store)
    get = GetInstagramCredentials(store)
    delete = DeleteInstagramCredentials(store)

    save.execute(instagram_account, "original-token")

    assert get.execute(replacement) is None

    save.execute(replacement, "replacement-token")

    assert get.execute(instagram_account) == "original-token"
    assert get.execute(replacement) == "replacement-token"

    delete.execute(instagram_account)

    assert get.execute(instagram_account) is None
    assert get.execute(replacement) == "replacement-token"

def test_discovery_token_is_independent_of_publishing_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    save = SaveInstagramCredentials(store)
    get = GetInstagramCredentials(store)

    assert save.execute(
        instagram_account,
        "publishing-token",
    )

    assert save.save_user_access_token(
        instagram_account,
        "  discovery-token  ",
    )

    assert get.execute(instagram_account) == "publishing-token"

    assert get.get_user_access_token(
        instagram_account
    ) == "discovery-token"

    assert len(store.secrets) == 2


def test_blank_discovery_token_preserves_saved_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    save = SaveInstagramCredentials(store)

    save.save_user_access_token(
        instagram_account,
        "original-token",
    )

    assert not save.save_user_access_token(
        instagram_account,
        "   ",
    )

    assert GetInstagramCredentials(store).get_user_access_token(
        instagram_account
    ) == "original-token"


def test_delete_discovery_token_preserves_publishing_token(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    save = SaveInstagramCredentials(store)
    get = GetInstagramCredentials(store)

    save.execute(instagram_account, "publishing-token")
    save.save_user_access_token(
        instagram_account,
        "discovery-token",
    )

    DeleteInstagramCredentials(store).delete_user_access_token(
        instagram_account
    )

    assert get.get_user_access_token(instagram_account) is None
    assert get.execute(instagram_account) == "publishing-token"


def test_missing_discovery_token_is_safe(
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    assert GetInstagramCredentials(store).get_user_access_token(
        instagram_account
    ) is None

    DeleteInstagramCredentials(store).delete_user_access_token(
        instagram_account
    )

    assert store.secrets == {}


@pytest.mark.parametrize("operation", ["save", "get", "delete"])
def test_discovery_token_storage_failures_are_wrapped(
    operation: str,
    instagram_account: Account,
    store: FakeCredentialStore,
) -> None:
    store.fail_operation = operation

    with pytest.raises(CredentialStorageError) as exc_info:
        if operation == "save":
            SaveInstagramCredentials(store).save_user_access_token(
                instagram_account,
                "discovery-token",
            )
        elif operation == "get":
            GetInstagramCredentials(store).get_user_access_token(
                instagram_account
            )
        else:
            DeleteInstagramCredentials(store).delete_user_access_token(
                instagram_account
            )

    assert isinstance(exc_info.value.__cause__, RuntimeError)
    assert "discovery-token" not in str(exc_info.value)

@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("123456789", "example_user"),
        InstagramAccountConfig("me", ""),
    ],
)
def test_delete_all_account_credentials(
    store: FakeCredentialStore,
    config: InstagramAccountConfig | None,
) -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=config,
    )

    other_account = Account(
        name="Other Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    legacy_key = InstagramCredentialKeys.access_token(account)
    user_key = InstagramCredentialKeys.user_access_token(account)

    other_key = InstagramCredentialKeys.user_access_token(
        other_account
    )

    store.save(legacy_key, "legacy-token")
    store.save(user_key, "discovery-token")
    store.save(other_key, "other-account-token")

    if config is not None and config.is_complete():
        identity_key = (
            InstagramCredentialKeys.identity_bound_access_token(
                account
            )
        )
        store.save(identity_key, "publishing-token")

    DeleteInstagramCredentials(store).delete_account_credentials(
        account
    )

    assert store.secrets == {
        other_key: "other-account-token",
    }

@pytest.mark.parametrize(
    "config",
    [
        None,
        InstagramAccountConfig("123456789", "example_user"),
        InstagramAccountConfig("me", ""),
    ],
)
def test_delete_all_account_credentials(
    store: FakeCredentialStore,
    config: InstagramAccountConfig | None,
) -> None:
    account = Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=config,
    )

    other_account = Account(
        name="Other Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
    )

    legacy_key = InstagramCredentialKeys.access_token(account)
    user_key = InstagramCredentialKeys.user_access_token(account)

    other_key = InstagramCredentialKeys.user_access_token(
        other_account
    )

    store.save(legacy_key, "legacy-token")
    store.save(user_key, "discovery-token")
    store.save(other_key, "other-account-token")

    if config is not None and config.is_complete():
        identity_key = (
            InstagramCredentialKeys.identity_bound_access_token(
                account
            )
        )
        store.save(identity_key, "publishing-token")

    DeleteInstagramCredentials(store).delete_account_credentials(
        account
    )

    assert store.secrets == {
        other_key: "other-account-token",
    }