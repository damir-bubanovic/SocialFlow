from unittest.mock import patch

import pytest
from keyring.errors import PasswordDeleteError

from socialflow.infrastructure.credentials.keyring_credential_store import (
    KeyringCredentialStore,
)


def test_save_credential():
    store = KeyringCredentialStore()

    with patch("keyring.set_password") as mocked:
        store.save("account-123", "secret-token")

    mocked.assert_called_once_with(
        "SocialFlow",
        "account-123",
        "secret-token",
    )


def test_get_credential():
    store = KeyringCredentialStore()

    with patch(
        "keyring.get_password",
        return_value="secret-token",
    ):
        result = store.get("account-123")

    assert result == "secret-token"


def test_get_missing_credential():
    store = KeyringCredentialStore()

    with patch("keyring.get_password", return_value=None):
        result = store.get("missing-account")

    assert result is None


def test_delete_credential():
    store = KeyringCredentialStore()

    with patch("keyring.delete_password") as mocked:
        store.delete("account-123")

    mocked.assert_called_once_with(
        "SocialFlow",
        "account-123",
    )

def test_delete_missing_credential_is_idempotent():
    store = KeyringCredentialStore()

    with (
        patch(
            "keyring.delete_password",
            side_effect=PasswordDeleteError("Credential not found."),
        ),
        patch(
            "keyring.get_password",
            return_value=None,
        ) as mocked_get,
    ):
        store.delete("missing-account")

    mocked_get.assert_called_once_with(
        "SocialFlow",
        "missing-account",
    )


def test_delete_preserves_failure_when_credential_remains():
    store = KeyringCredentialStore()
    deletion_error = PasswordDeleteError("Credential deletion failed.")

    with (
        patch(
            "keyring.delete_password",
            side_effect=deletion_error,
        ),
        patch(
            "keyring.get_password",
            return_value="secret-token",
        ) as mocked_get,
        pytest.raises(PasswordDeleteError) as captured,
    ):
        store.delete("account-123")

    assert captured.value is deletion_error

    mocked_get.assert_called_once_with(
        "SocialFlow",
        "account-123",
    )


def test_delete_preserves_failure_when_absence_cannot_be_verified():
    store = KeyringCredentialStore()
    deletion_error = PasswordDeleteError("Credential deletion failed.")

    with (
        patch(
            "keyring.delete_password",
            side_effect=deletion_error,
        ),
        patch(
            "keyring.get_password",
            side_effect=RuntimeError("Credential lookup failed."),
        ) as mocked_get,
        pytest.raises(PasswordDeleteError) as captured,
    ):
        store.delete("account-123")

    assert captured.value is deletion_error

    mocked_get.assert_called_once_with(
        "SocialFlow",
        "account-123",
    )