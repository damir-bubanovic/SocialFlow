"""Independent tests for account credential persistence."""

from unittest.mock import Mock, call

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.views.accounts_page.credential_persistence import (
    AccountCredentialPersistence,
)


@pytest.fixture
def persistence():
    deps = Mock()
    account = Mock()

    account.destination = PublishingDestination.FACEBOOK

    deps.form.selected_facebook_page_token.return_value = (
        "test-page-token"
    )

    deps.resolve_facebook.return_value = deps.facebook
    deps.resolve_instagram.return_value = deps.instagram
    deps.instagram.execute.return_value = True

    component = AccountCredentialPersistence(
        account_form=deps.form,
        save_facebook_credentials=deps.resolve_facebook,
        save_instagram_credentials=deps.resolve_instagram,
    )

    return component, deps, account


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_facebook_rejects_other_destinations(
    persistence,
    destination,
):
    component, deps, account = persistence
    account.destination = destination

    result = component.save_selected_facebook_page_token(
        account
    )

    assert result is None
    assert deps.mock_calls == []


@pytest.mark.parametrize("token", [None, ""])
def test_facebook_ignores_missing_selected_token(
    persistence,
    token,
):
    component, deps, account = persistence

    deps.form.selected_facebook_page_token.return_value = token

    component.save_selected_facebook_page_token(account)

    assert deps.mock_calls == [
        call.form.selected_facebook_page_token(),
    ]


def test_facebook_persists_selected_token(persistence):
    component, deps, account = persistence

    result = component.save_selected_facebook_page_token(
        account
    )

    assert result is None

    assert deps.mock_calls == [
        call.form.selected_facebook_page_token(),
        call.resolve_facebook(),
        call.facebook.execute(account, "test-page-token"),
    ]


def test_facebook_requires_secure_storage(persistence):
    component, deps, account = persistence

    deps.resolve_facebook.return_value = None

    with pytest.raises(
        CredentialStorageError,
        match="Secure Facebook credential storage is unavailable",
    ):
        component.save_selected_facebook_page_token(account)

    deps.facebook.execute.assert_not_called()
    deps.resolve_instagram.assert_not_called()


def test_facebook_propagates_storage_failure(persistence):
    component, deps, account = persistence

    error = CredentialStorageError("storage failure")
    deps.facebook.execute.side_effect = error

    with pytest.raises(CredentialStorageError) as caught:
        component.save_selected_facebook_page_token(account)

    assert caught.value is error

    deps.facebook.execute.assert_called_once_with(
        account,
        "test-page-token",
    )


def test_facebook_resolves_current_service(persistence):
    component, deps, account = persistence

    component.save_selected_facebook_page_token(account)

    deps.reset_mock()
    deps.resolve_facebook.return_value = deps.replacement

    component.save_selected_facebook_page_token(account)

    deps.facebook.execute.assert_not_called()
    deps.replacement.execute.assert_called_once_with(
        account,
        "test-page-token",
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
    ],
)
def test_instagram_rejects_other_destinations(
    persistence,
    destination,
):
    component, deps, account = persistence
    account.destination = destination

    result = component.save_instagram_access_token(
        account,
        "test-token",
    )

    assert result is False
    assert deps.mock_calls == []


@pytest.mark.parametrize(
    "token",
    ["", " ", "   ", "\t\n"],
)
def test_instagram_ignores_blank_token(
    persistence,
    token,
):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    result = component.save_instagram_access_token(
        account,
        token,
    )

    assert result is False
    assert deps.mock_calls == []


@pytest.mark.parametrize("saved", [True, False])
def test_instagram_preserves_storage_result(
    persistence,
    saved,
):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    deps.instagram.execute.return_value = saved

    result = component.save_instagram_access_token(
        account,
        "test-token",
    )

    assert result is saved

    assert deps.mock_calls == [
        call.resolve_instagram(),
        call.instagram.execute(account, "test-token"),
    ]


def test_instagram_forwards_original_nonblank_token(
    persistence,
):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    token = "  test-token  "

    result = component.save_instagram_access_token(
        account,
        token,
    )

    assert result is True

    deps.instagram.execute.assert_called_once_with(
        account,
        token,
    )

    deps.form.selected_facebook_page_token.assert_not_called()
    deps.resolve_facebook.assert_not_called()


def test_instagram_requires_secure_storage(persistence):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    deps.resolve_instagram.return_value = None

    with pytest.raises(
        CredentialStorageError,
        match="Secure Instagram credential storage is unavailable",
    ):
        component.save_instagram_access_token(
            account,
            "test-token",
        )

    deps.instagram.execute.assert_not_called()
    deps.resolve_facebook.assert_not_called()


def test_instagram_propagates_storage_failure(persistence):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    error = CredentialStorageError("storage failure")
    deps.instagram.execute.side_effect = error

    with pytest.raises(CredentialStorageError) as caught:
        component.save_instagram_access_token(
            account,
            "test-token",
        )

    assert caught.value is error

    deps.instagram.execute.assert_called_once_with(
        account,
        "test-token",
    )


def test_instagram_resolves_current_service(persistence):
    component, deps, account = persistence
    account.destination = PublishingDestination.INSTAGRAM

    component.save_instagram_access_token(
        account,
        "first-token",
    )

    deps.reset_mock()

    deps.resolve_instagram.return_value = deps.replacement
    deps.replacement.execute.return_value = False

    result = component.save_instagram_access_token(
        account,
        "second-token",
    )

    assert result is False

    deps.instagram.execute.assert_not_called()

    deps.replacement.execute.assert_called_once_with(
        account,
        "second-token",
    )
