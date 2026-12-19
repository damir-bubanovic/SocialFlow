import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from .helpers import (
    FakeCredentialStore,
    create_page,
    create_instagram_account,
    select_platform,
)


def test_create_instagram_account_saves_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    account = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(account)

    assert store.secrets[key] == "original-secret-token"
    assert account.instagram_config.instagram_user_id == "12345"
    assert "original-secret-token" not in repr(account)
    assert page.account_status.property("status") == "success"


def test_create_instagram_account_normalizes_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page, token="  secret-token  ")

    account = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(account)

    assert store.secrets[key] == "secret-token"


def test_create_instagram_account_without_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page, token="")

    assert len(repository.all()) == 1
    assert store.secrets == {}
    assert page.account_status.property("status") == "success"


def test_create_instagram_account_reports_save_failure(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    store.fail_save = True

    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    # Current behavior: the account remains after a credential failure.
    assert len(repository.all()) == 1
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"


def test_edit_instagram_account_replaces_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)
    original = repository.all()[0]

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(updated)

    assert updated.id == original.id
    assert store.secrets[key] == "replacement-secret-token"
    assert page.account_status.property("status") == "success"


def test_edit_instagram_account_with_blank_token_preserves_existing(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_access_token_input.clear()
    page.account_form.name_input.setText("Renamed Instagram")
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(updated)

    assert updated.name == "Renamed Instagram"
    assert store.secrets[key] == "original-secret-token"


@pytest.mark.parametrize(
    "replacement_token",
    ["", " ", "\t\n"],
)
def test_edit_instagram_user_id_without_replacement_token_is_rejected(
    qtbot,
    tmp_path,
    replacement_token: str,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        replacement_token
    )
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


def test_edit_instagram_username_preserves_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_username_input.setText(
        "renamed_instagram_user"
    )
    page.update_button.click()

    updated = repository.all()[0]

    assert updated.id == original.id
    assert updated.instagram_config.instagram_user_id == "12345"
    assert updated.instagram_config.username == "renamed_instagram_user"
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "success"


def test_edit_normalized_instagram_user_id_preserves_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("  12345  ")
    page.update_button.click()

    updated = repository.all()[0]

    assert updated.id == original.id
    assert updated.instagram_config.instagram_user_id == "12345"
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "success"


def test_edit_instagram_user_id_with_replacement_token(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        "  replacement-secret-token  "
    )
    page.update_button.click()

    updated = repository.all()[0]

    new_key = InstagramCredentialKeys.identity_bound_access_token(
        updated
    )

    assert updated.id == original.id
    assert updated.instagram_config.instagram_user_id == "67890"
    assert new_key != key
    assert key not in store.secrets
    assert store.secrets == {
        new_key: "replacement-secret-token",
    }
    assert page.account_status.property("status") == "success"
    assert page.account_form.instagram_access_token_input.text() == ""


def test_edit_instagram_user_id_preserves_identity_when_token_save_fails(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )

    store.fail_save = True
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


def test_edit_instagram_user_id_preserves_credentials_when_update_fails(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    def fail_update(_current, _updated) -> None:
        raise OSError("Simulated account persistence failure")

    monkeypatch.setattr(repository, "update", fail_update)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("67890")
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "error"
    assert page.account_form.instagram_access_token_input.text() == ""


def test_edit_instagram_account_reports_save_failure(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Updated Instagram")
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )

    store.fail_save = True
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(updated)

    # Current behavior: account metadata is updated before token saving.
    assert updated.name == "Updated Instagram"
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "error"



@pytest.mark.parametrize(
    "user_id",
    ["", "me", "123:456", "１２３"],
)
def test_create_instagram_account_rejects_invalid_id_with_token(
    qtbot,
    tmp_path,
    user_id: str,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.INSTAGRAM)

    form = page.account_form
    form.name_input.setText("Instagram Account")
    form.instagram_user_id_input.setText(user_id)
    form.instagram_access_token_input.setText("test-publishing-token")
    form.instagram_user_token_input.setText("test-discovery-token")

    form.add_button.click()

    assert repository.all() == ()
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"
    assert form.instagram_access_token_input.text() == ""
    assert form.instagram_user_token_input.text() == ""