from dataclasses import replace

import pytest

from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)

from .helpers import (
    FakeCredentialStore,
    create_page,
    create_instagram_account,
)


@pytest.fixture
def incomplete_account_page(qtbot, tmp_path):
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    old_key = InstagramCredentialKeys.identity_bound_access_token(
        original
    )

    incomplete = replace(
        original,
        instagram_config=InstagramAccountConfig(
            instagram_user_id="me",
            username="example_user",
        ),
    )

    repository.update(original, incomplete)

    store.delete(old_key)

    legacy_key = InstagramCredentialKeys.access_token(incomplete)
    store.save(legacy_key, "unverified-legacy-token")

    # noinspection PyProtectedMember
    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    return page, repository, store, incomplete, legacy_key


def test_gui_repairs_incomplete_instagram_identity(
    incomplete_account_page,
) -> None:
    page, repository, store, original, legacy_key = (
        incomplete_account_page
    )

    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    updated = repository.all()[0]

    new_key = InstagramCredentialKeys.identity_bound_access_token(
        updated
    )

    assert updated.id == original.id
    assert updated.instagram_config.instagram_user_id == "67890"
    assert legacy_key not in store.secrets
    assert store.secrets == {
        new_key: "replacement-secret-token",
    }
    assert page.account_status.property("status") == "success"
    assert page.account_form.instagram_access_token_input.text() == ""


@pytest.mark.parametrize("token", ["", " ", "\t\n"])
def test_gui_repair_requires_replacement_token(
    incomplete_account_page,
    token,
) -> None:
    page, repository, store, original, legacy_key = (
        incomplete_account_page
    )

    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(token)
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


def test_gui_repair_preserves_metadata_when_token_save_fails(
    incomplete_account_page,
) -> None:
    page, repository, store, original, legacy_key = (
        incomplete_account_page
    )

    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )

    store.fail_save = True
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


@pytest.mark.parametrize(
    "user_id",
    ["", "me", "123:456", "１２３"],
)
def test_gui_repair_rejects_invalid_replacement_identity(
    incomplete_account_page,
    user_id,
) -> None:
    page, repository, store, original, legacy_key = (
        incomplete_account_page
    )

    page.account_form.instagram_user_id_input.setText(user_id)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == {
        legacy_key: "unverified-legacy-token",
    }
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


@pytest.mark.parametrize("user_id", ["", "me", "１２３"])
def test_gui_rejects_invalid_identity_for_complete_account(
    qtbot,
    tmp_path,
    user_id,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(
        original
    )

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText(user_id)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == {
        key: "original-secret-token",
    }
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""