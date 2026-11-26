from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from .helpers import FakeCredentialStore, create_page, create_instagram_account


def test_create_instagram_account_saves_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page)

    account = repository.all()[0]
    key = InstagramCredentialKeys.access_token(account)

    assert store.secrets[key] == "original-secret-token"
    assert account.instagram_config.instagram_user_id == "12345"
    assert "original-secret-token" not in repr(account)
    assert page.account_status.property("status") == "success"


def test_create_instagram_account_normalizes_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page, token="  secret-token  ")

    account = repository.all()[0]
    key = InstagramCredentialKeys.access_token(account)

    assert store.secrets[key] == "secret-token"


def test_create_instagram_account_without_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page, token="")

    assert len(repository.all()) == 1
    assert store.secrets == {}
    assert page.account_status.property("status") == "success"


def test_create_instagram_account_reports_save_failure(qtbot) -> None:
    store = FakeCredentialStore()
    store.fail_save = True

    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page)

    # Current behavior: the account remains after a credential failure.
    assert len(repository.all()) == 1
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"


def test_edit_instagram_account_replaces_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page)
    original = repository.all()[0]

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.access_token(updated)

    assert updated.id == original.id
    assert store.secrets[key] == "replacement-secret-token"
    assert page.account_status.property("status") == "success"


def test_edit_instagram_account_with_blank_token_preserves_existing(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Renamed Instagram")
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.access_token(updated)

    assert updated.name == "Renamed Instagram"
    assert store.secrets[key] == "original-secret-token"


def test_edit_instagram_user_id_preserves_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_id_input.setText("67890")
    page.update_button.click()

    updated = repository.all()[0]
    key = InstagramCredentialKeys.access_token(updated)

    assert updated.instagram_config.instagram_user_id == "67890"
    assert store.secrets[key] == "original-secret-token"


def test_edit_instagram_account_reports_save_failure(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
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
    key = InstagramCredentialKeys.access_token(updated)

    # Current behavior: account metadata is updated before token saving.
    assert updated.name == "Updated Instagram"
    assert store.secrets[key] == "original-secret-token"
    assert page.account_status.property("status") == "error"
