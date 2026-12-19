"""Regression tests for application test isolation."""

import pytest

from socialflow.infrastructure.credentials.keyring_credential_store import (
    KeyringCredentialStore,
)
from socialflow.infrastructure.storage.app_paths import AppPaths
from socialflow.infrastructure.storage.data_directory import (
    data_directory,
)


@pytest.mark.parametrize(
    "key",
    ["test-isolation-key", "test-isolation-key"],
    ids=["first-test", "second-test"],
)
def test_application_state_is_isolated(
    tmp_path,
    key: str,
) -> None:
    directory = data_directory()

    assert directory.parent == tmp_path

    paths = AppPaths(directory)
    store = KeyringCredentialStore()

    assert not paths.accounts_file.exists()
    assert store.get(key) is None

    directory.mkdir(parents=True, exist_ok=True)

    paths.accounts_file.write_text(
        "[]",
        encoding="utf-8",
    )

    store.save(key, "test-secret")

    assert paths.accounts_file.is_file()
    assert store.get(key) == "test-secret"


def test_isolated_credential_deletion() -> None:
    store = KeyringCredentialStore()
    key = "test-deletion-key"

    store.save(key, "test-secret")

    assert store.get(key) == "test-secret"

    store.delete(key)

    assert store.get(key) is None

    store.delete(key)

    assert store.get(key) is None