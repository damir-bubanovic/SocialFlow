from unittest.mock import Mock

from PySide6.QtGui import QClipboard
from PySide6.QtWidgets import QLineEdit

from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.core.destination import PublishingDestination
from .helpers import FakeCredentialStore, create_page, select_platform, create_instagram_account


def test_create_clears_token_from_form(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    assert page.account_form.instagram_access_token() == ""


def test_update_clears_token_from_form(qtbot, tmp_path) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_access_token_input.setText(
        "replacement-secret-token"
    )
    page.update_button.click()

    assert page.account_form.instagram_access_token() == ""


def test_switching_to_facebook_does_not_save_instagram_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.INSTAGRAM)
    page.account_form.instagram_access_token_input.setText(
        "should-not-be-saved"
    )
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Facebook Account")
    page.account_form.add_button.click()

    assert repository.all()[0].destination == (
        PublishingDestination.FACEBOOK
    )
    assert store.secrets == {}

def test_saved_instagram_token_is_restored_and_copyable(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    clipboard = Mock()
    application = Mock()
    application.clipboard.return_value = clipboard

    monkeypatch.setattr(
        "socialflow.ui.widgets.sensitive_text_copy_button.QApplication",
        application,
    )

    create_instagram_account(page)
    page.account_list.setCurrentRow(0)

    form = page.account_form

    assert (
            form.instagram_account_selector.currentText()
            == "Saved: example_user"
    )

    token_input = form.instagram_access_token_input
    visibility_button = form.instagram_access_token_visibility_button
    copy_button = form.instagram_access_token_copy_button

    assert token_input.text() == "original-secret-token"
    assert token_input.echoMode() == QLineEdit.EchoMode.Password
    assert not copy_button.isEnabled()

    copy_button.copy_secret()
    clipboard.setText.assert_not_called()

    visibility_button.click()

    assert token_input.echoMode() == QLineEdit.EchoMode.Normal
    assert copy_button.isEnabled()

    copy_button.click()

    clipboard.setText.assert_called_once_with(
        "original-secret-token",
        QClipboard.Mode.Clipboard,
    )

    assert copy_button.toolTip() == (
        "Access token copied to clipboard"
    )

    visibility_button.click()

    assert token_input.echoMode() == QLineEdit.EchoMode.Password
    assert not copy_button.isEnabled()


def test_new_account_clears_and_remasks_restored_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    key = InstagramCredentialKeys.identity_bound_access_token(
        repository.all()[0]
    )

    page.account_list.setCurrentRow(0)

    form = page.account_form
    form.instagram_access_token_visibility_button.click()

    page.new_account_button.click()
    select_platform(page, PublishingDestination.INSTAGRAM)

    assert form.instagram_access_token_input.text() == ""
    assert (
        form.instagram_access_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert not form.instagram_access_token_copy_button.isEnabled()
    assert store.secrets[key] == "original-secret-token"


def test_changing_instagram_id_discards_restored_token(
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

    form = page.account_form
    form.instagram_access_token_visibility_button.click()
    form.instagram_user_id_input.setText("67890")

    assert form.instagram_access_token_input.text() == ""
    assert (
        form.instagram_access_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert not form.instagram_access_token_copy_button.isEnabled()

    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == {key: "original-secret-token"}
    assert page.account_status.property("status") == "error"


def test_unchanged_restored_token_does_not_overwrite_newer_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    key = InstagramCredentialKeys.identity_bound_access_token(
        repository.all()[0]
    )

    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.instagram_access_token_input.text()
        == "original-secret-token"
    )

    store.secrets[key] = "newer-secret-token"
    store.fail_save = True

    page.account_form.name_input.setText("Renamed Instagram")
    page.update_button.click()

    assert repository.all()[0].name == "Renamed Instagram"
    assert store.secrets[key] == "newer-secret-token"
    assert page.account_status.property("status") == "success"


def test_missing_instagram_token_restores_empty_input(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page, token="")
    page.account_list.setCurrentRow(0)

    form = page.account_form

    assert form.instagram_access_token_input.text() == ""
    assert (
        form.instagram_access_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )
    assert not form.instagram_access_token_copy_button.isEnabled()


def test_instagram_token_read_failure_is_safe(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    monkeypatch.setattr(
        store,
        "get",
        Mock(side_effect=RuntimeError("sensitive-storage-error")),
    )

    page.account_list.setCurrentRow(0)

    assert page.account_form.instagram_access_token_input.text() == ""
    assert page.account_status.property("status") == "warning"
    assert page.account_status.text() == (
        "The saved Instagram access token could not be retrieved."
    )


def test_instagram_token_load_does_not_overwrite_new_input(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    def read_token(key: str) -> str | None:
        if key.endswith(":user_access_token"):
            return None

        page.account_form.instagram_access_token_input.setText(
            "newly-entered-token"
        )
        return "original-secret-token"

    monkeypatch.setattr(store, "get", read_token)

    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.instagram_access_token_input.text()
        == "newly-entered-token"
    )


def test_instagram_token_load_discards_stale_selection(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    def read_token(key: str) -> str | None:
        if key.endswith(":user_access_token"):
            return None

        page.new_account_button.click()
        return "original-secret-token"

    monkeypatch.setattr(store, "get", read_token)

    page.account_list.setCurrentRow(0)

    assert page.account_list.selected_account() is None
    assert page.account_form.instagram_access_token_input.text() == ""
    assert not page.account_form.instagram_access_token_copy_button.isEnabled()

def test_saved_instagram_discovery_token_is_restored(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    account = repository.all()[0]
    user_key = InstagramCredentialKeys.user_access_token(account)

    store.save(user_key, "saved-user-token")

    page.account_list.setCurrentRow(0)

    form = page.account_form

    assert (
        form.instagram_user_access_token()
        == "saved-user-token"
    )

    assert form.instagram_user_access_token_for_save() == ""

    assert (
        form.instagram_user_token_input.echoMode()
        == QLineEdit.EchoMode.Password
    )

    assert not form.instagram_user_token_copy_button.isEnabled()

    assert (
        form.instagram_access_token()
        == "original-secret-token"
    )


def test_discovery_token_load_does_not_overwrite_new_input(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    user_key = InstagramCredentialKeys.user_access_token(
        repository.all()[0]
    )

    original_get = store.get

    def read_token(key: str) -> str | None:
        if key == user_key:
            page.account_form.instagram_user_token_input.setText(
                "newly-entered-user-token"
            )
            return "old-user-token"

        return original_get(key)

    monkeypatch.setattr(store, "get", read_token)

    page.account_list.setCurrentRow(0)

    form = page.account_form

    assert (
        form.instagram_user_access_token()
        == "newly-entered-user-token"
    )

    assert (
        form.instagram_user_access_token_for_save()
        == "newly-entered-user-token"
    )

    assert (
        form.instagram_access_token()
        == "original-secret-token"
    )


def test_discovery_token_read_failure_preserves_publishing_token(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    user_key = InstagramCredentialKeys.user_access_token(
        repository.all()[0]
    )

    original_get = store.get

    def read_token(key: str) -> str | None:
        if key == user_key:
            raise RuntimeError("Sensitive retrieval failure")

        return original_get(key)

    monkeypatch.setattr(store, "get", read_token)

    page.account_list.setCurrentRow(0)

    form = page.account_form

    assert form.instagram_user_access_token() == ""

    assert (
        form.instagram_access_token()
        == "original-secret-token"
    )

    assert page.account_status.property("status") == "warning"

    assert page.account_status.text() == (
        "The saved Instagram User access token could not be retrieved."
    )

def test_instagram_creation_persists_both_tokens(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.INSTAGRAM)

    page.account_form.instagram_user_token_input.setText(
        "discovery-token"
    )

    create_instagram_account(page)

    account = repository.all()[0]

    assert store.secrets == {
        InstagramCredentialKeys.identity_bound_access_token(
            account
        ): "original-secret-token",
        InstagramCredentialKeys.user_access_token(
            account
        ): "discovery-token",
    }

    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.instagram_user_access_token()
        == "discovery-token"
    )


def test_existing_instagram_account_saves_discovery_token(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]

    page.account_list.setCurrentRow(0)
    page.account_form.instagram_user_token_input.setText(
        "discovery-token"
    )

    page.update_button.click()

    assert repository.all()[0].id == original.id

    assert store.secrets == {
        InstagramCredentialKeys.identity_bound_access_token(
            original
        ): "original-secret-token",
        InstagramCredentialKeys.user_access_token(
            original
        ): "discovery-token",
    }

    assert page.account_status.property("status") == "success"


def test_unchanged_restored_user_token_is_not_overwritten(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store, tmp_path)
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    user_key = InstagramCredentialKeys.user_access_token(original)

    store.save(user_key, "original-discovery-token")

    page.account_list.setCurrentRow(0)

    assert (
        page.account_form.instagram_user_access_token()
        == "original-discovery-token"
    )

    store.save(user_key, "newer-discovery-token")
    store.fail_save = True

    page.account_form.name_input.setText("Renamed Instagram")
    page.update_button.click()

    assert repository.all()[0].name == "Renamed Instagram"
    assert store.secrets[user_key] == "newer-discovery-token"
    assert page.account_status.property("status") == "success"