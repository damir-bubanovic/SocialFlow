from PySide6.QtWidgets import QLineEdit
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from .helpers import (
    FakeCredentialStore,
    create_page,
    select_platform,
    select_discovered_page,
    create_facebook_account,
)


def test_creating_facebook_account_saves_page_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(account)

    assert store.secrets[key] == "secret-page-token"
    assert "secret-page-token" not in repr(account)


def test_editing_facebook_account_replaces_page_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)
    account_id = repository.all()[0].id

    page.account_list.setCurrentRow(0)
    select_discovered_page(
        page,
        page_id="456",
        page_name="Second Page",
        token="replacement-page-token",
    )
    page.update_button.click()

    updated = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(updated)

    assert updated.id == account_id
    assert updated.facebook_config.page_id == "456"
    assert store.secrets[key] == "replacement-page-token"


def test_renaming_facebook_account_preserves_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Renamed Account")
    page.update_button.click()

    account = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(account)

    assert account.name == "Renamed Account"
    assert store.secrets[key] == "secret-page-token"


def test_failed_facebook_token_save_reports_error(qtbot) -> None:
    store = FakeCredentialStore()
    store.fail_save = True

    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    assert repository.all() == ()
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"


def test_user_token_is_never_saved_as_page_token(qtbot) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Facebook Account")
    select_platform(page, PublishingDestination.FACEBOOK)

    page.account_form.facebook_user_token_input.setText(
        "temporary-user-access-token"
    )

    select_discovered_page(
        page,
        token="actual-page-access-token",
    )
    page.account_form.add_button.click()

    account = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(account)

    assert store.secrets[key] == "actual-page-access-token"
    user_key = FacebookCredentialKeys.user_access_token(account)

    assert store.secrets[user_key] == "temporary-user-access-token"
    assert store.secrets[key] == "actual-page-access-token"
    assert page.account_form.facebook_user_token_input.text() == ""


def test_discovered_page_requires_credential_save_service(qtbot) -> None:
    store = FakeCredentialStore()
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    create_facebook_account(page)

    assert repository.all() == ()
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"

def test_existing_account_saves_and_restores_user_token(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]

    user_key = FacebookCredentialKeys.user_access_token(account)
    page_key = FacebookCredentialKeys.page_access_token(account)

    page.account_list.setCurrentRow(0)

    page.account_form.facebook_user_token_input.setText(
        "extended-user-token"
    )

    page.update_button.click()

    assert store.secrets[user_key] == "extended-user-token"
    assert store.secrets[page_key] == "secret-page-token"

    page.account_list.setCurrentRow(0)

    form = page.account_form
    token_input = form.facebook_user_token_input

    assert token_input.text() == "extended-user-token"

    assert token_input.echoMode() == (
        QLineEdit.EchoMode.Password
    )

    form.facebook_user_token_visibility_button.click()

    assert token_input.echoMode() == (
        QLineEdit.EchoMode.Normal
    )

    assert token_input.text() == "extended-user-token"


def test_missing_user_token_restores_empty_input(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, _repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    page.account_list.setCurrentRow(0)

    token_input = page.account_form.facebook_user_token_input

    assert token_input.text() == ""

    assert token_input.placeholderText() == (
        "Facebook user access token"
    )

    with qtbot.assertNotEmitted(
        page.account_form.facebook_discovery_requested
    ):
        page.account_form.facebook_discover_button.click()


def test_user_token_is_preserved_when_page_id_changes(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]

    user_key = FacebookCredentialKeys.user_access_token(
        account
    )

    store.save(user_key, "extended-user-token")

    page.account_list.setCurrentRow(0)

    form = page.account_form

    form.facebook_page_id_input.setText("456")

    assert form.facebook_user_token_input.text() == (
        "extended-user-token"
    )


def test_new_account_clears_displayed_user_token(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]

    user_key = FacebookCredentialKeys.user_access_token(
        account
    )

    store.save(user_key, "extended-user-token")

    page.account_list.setCurrentRow(0)

    form = page.account_form

    form.facebook_user_token_visibility_button.click()

    page.new_account_button.click()

    select_platform(
        page,
        PublishingDestination.FACEBOOK,
    )

    assert form.facebook_user_token_input.text() == ""

    assert form.facebook_user_token_input.echoMode() == (
        QLineEdit.EchoMode.Password
    )

    assert store.secrets[user_key] == "extended-user-token"


def test_blank_user_token_preserves_saved_credential(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]

    user_key = FacebookCredentialKeys.user_access_token(
        account
    )

    store.save(user_key, "extended-user-token")

    page.account_list.setCurrentRow(0)

    page.account_form.facebook_user_token_input.clear()

    page.update_button.click()

    assert store.secrets[user_key] == "extended-user-token"


def test_user_token_save_failure_preserves_page_token(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    account = repository.all()[0]

    page_key = FacebookCredentialKeys.page_access_token(
        account
    )

    user_key = FacebookCredentialKeys.user_access_token(
        account
    )

    store.save(user_key, "original-user-token")

    page.account_list.setCurrentRow(0)

    page.account_form.facebook_user_token_input.setText(
        "replacement-user-token"
    )

    store.fail_save = True

    page.update_button.click()

    assert repository.all()[0].id == account.id

    assert store.secrets[page_key] == "secret-page-token"
    assert store.secrets[user_key] == "original-user-token"

    assert page.account_status.property("status") == "error"