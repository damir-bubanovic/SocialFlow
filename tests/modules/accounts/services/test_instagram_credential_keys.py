from dataclasses import replace

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)


def make_account(
    instagram_user_id: str = "123456789",
    username: str = "example_user",
) -> Account:
    return Account(
        name="Instagram Account",
        destination=PublishingDestination.INSTAGRAM,
        instagram_config=InstagramAccountConfig(
            instagram_user_id=instagram_user_id,
            username=username,
        ),
    )


def test_identity_bound_access_token_key() -> None:
    account = make_account()

    assert InstagramCredentialKeys.identity_bound_access_token(
        account
    ) == f"instagram:{account.id}:123456789:access_token"


def test_identity_bound_key_preserves_legacy_key() -> None:
    account = make_account()

    assert InstagramCredentialKeys.access_token(
        account
    ) == f"instagram:{account.id}:access_token"

    assert (
        InstagramCredentialKeys.identity_bound_access_token(account)
        != InstagramCredentialKeys.access_token(account)
    )


def test_identity_bound_key_changes_with_remote_identity() -> None:
    original = make_account()

    updated = replace(
        original,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="example_user",
        ),
    )

    assert updated.id == original.id

    assert (
        InstagramCredentialKeys.identity_bound_access_token(original)
        != InstagramCredentialKeys.identity_bound_access_token(updated)
    )


def test_identity_bound_key_is_independent_of_account_name() -> None:
    original = make_account()
    updated = replace(original, name="Renamed Instagram")

    assert (
        InstagramCredentialKeys.identity_bound_access_token(original)
        == InstagramCredentialKeys.identity_bound_access_token(updated)
    )


def test_identity_bound_key_is_independent_of_username() -> None:
    original = make_account()

    updated = replace(
        original,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="123456789",
            username="renamed_user",
        ),
    )

    assert (
        InstagramCredentialKeys.identity_bound_access_token(original)
        == InstagramCredentialKeys.identity_bound_access_token(updated)
    )


def test_identity_bound_key_normalizes_user_id() -> None:
    original = make_account()

    updated = replace(
        original,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="  123456789  ",
            username="example_user",
        ),
    )

    assert (
        InstagramCredentialKeys.identity_bound_access_token(original)
        == InstagramCredentialKeys.identity_bound_access_token(updated)
    )


def test_identity_bound_keys_are_isolated_by_account_uuid() -> None:
    first = make_account()
    second = make_account()

    assert first.id != second.id

    assert (
        InstagramCredentialKeys.identity_bound_access_token(first)
        != InstagramCredentialKeys.identity_bound_access_token(second)
    )


@pytest.mark.parametrize(
    "instagram_user_id",
    [
        "",
        " ",
        "me",
        "123abc",
        "123:456",
        "123/456",
        "123?fields=id",
        "123#fragment",
        "123 456",
        "123\n456",
        "+123456",
        "-123456",
        "123.456",
        "１２３４５６",
        "١٢٣٤٥٦",
        "²",
    ],
)
def test_identity_bound_key_rejects_invalid_user_id(
    instagram_user_id: str,
) -> None:
    account = make_account(
        instagram_user_id=instagram_user_id,
    )

    with pytest.raises(ValueError):
        InstagramCredentialKeys.identity_bound_access_token(account)


def test_identity_bound_key_rejects_missing_configuration() -> None:
    account = replace(
        make_account(),
        instagram_config=None,
    )

    with pytest.raises(ValueError):
        InstagramCredentialKeys.identity_bound_access_token(account)


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
    ],
)
def test_identity_bound_key_rejects_non_instagram_account(
    destination: PublishingDestination,
) -> None:
    account = replace(
        make_account(),
        destination=destination,
    )

    with pytest.raises(ValueError):
        InstagramCredentialKeys.identity_bound_access_token(account)

def test_user_access_token_key() -> None:
    account = make_account()

    assert InstagramCredentialKeys.user_access_token(
        account
    ) == f"instagram:{account.id}:user_access_token"


def test_user_access_token_key_is_independent_of_identity() -> None:
    original = make_account()

    updated = replace(
        original,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="987654321",
            username="another_user",
        ),
    )

    assert (
        InstagramCredentialKeys.user_access_token(original)
        == InstagramCredentialKeys.user_access_token(updated)
    )


def test_user_access_token_key_supports_incomplete_account() -> None:
    account = replace(make_account(), instagram_config=None)

    assert InstagramCredentialKeys.user_access_token(
        account
    ) == f"instagram:{account.id}:user_access_token"


def test_user_access_token_key_isolated_by_uuid() -> None:
    assert (
        InstagramCredentialKeys.user_access_token(make_account())
        != InstagramCredentialKeys.user_access_token(make_account())
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
    ],
)
def test_user_access_token_key_rejects_other_platforms(
    destination: PublishingDestination,
) -> None:
    account = replace(make_account(), destination=destination)

    with pytest.raises(ValueError):
        InstagramCredentialKeys.user_access_token(account)