import pytest

from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
)

from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)



from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount


from .helpers import (
    InMemoryAccountRepository, create_accounts_page, select_platform,
)


def test_accounts_page_adds_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    assert page.account_list.count() == 1
    assert (
        page.account_list.item(0).text()
        == "SocialFlow Facebook - Facebook"
    )


def test_accounts_page_shows_success_after_adding_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_form.add_button.click()

    assert page.account_status.text() == "Account added."
    assert page.account_status.property("status") == "success"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.SUCCESS
    assert notification.title == 'Account added'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_rejects_empty_account_name(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("   ")
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_form.add_button.click()

    assert page.account_list.count() == 0
    assert page.account_status.text() == "Account could not be added."
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account creation failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_rejects_duplicate_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_form.add_button.click()

    assert page.account_list.count() == 1
    assert page.account_status.text() == "Account could not be added."
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account creation failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_removes_selected_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    page.remove_button.click()

    assert page.account_list.count() == 0


def test_accounts_page_ignores_remove_without_selection(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.remove_button.click()

    assert page.account_list.count() == 0


def test_remove_button_is_disabled_without_selection(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert not page.remove_button.isEnabled()


def test_remove_button_is_enabled_when_account_is_selected(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    assert page.remove_button.isEnabled()


def test_accounts_page_shows_status_after_removing_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.remove_button.click()

    assert page.account_status.text() == "Account removed."
    assert page.account_status.property("status") == "success"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.SUCCESS
    assert notification.title == 'Account removed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_shows_error_when_account_cannot_be_removed(
    qtbot,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="SocialFlow Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    repository.remove(account)
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.remove_button.click()

    assert page.account_status.text() == "Account could not be removed."
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account removal failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_update_button_is_disabled_without_selection(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    assert not page.update_button.isEnabled()


def test_update_button_is_enabled_when_account_is_selected(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    assert page.update_button.isEnabled()


def test_accounts_page_updates_selected_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    page.account_form.name_input.setText("Main Facebook")
    page.update_button.click()

    assert page.account_list.count() == 1
    assert page.account_list.item(0).text() == "Main Facebook - Facebook"


def test_accounts_page_shows_status_after_updating_account(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("SocialFlow Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Main Facebook")
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    assert page.account_status.text() == "Account updated."
    assert page.account_status.property("status") == "success"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.SUCCESS
    assert notification.title == 'Account updated'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_accounts_page_emits_accounts_changed_after_add(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)

    with qtbot.waitSignal(page.accounts_changed):
        page.account_form.add_button.click()


def test_accounts_page_emits_accounts_changed_after_update(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)
    page.account_form.name_input.setText("Updated Facebook")

    with qtbot.waitSignal(page.accounts_changed):
        page.update_button.click()


def test_accounts_page_emits_accounts_changed_after_remove(qtbot) -> None:
    page = create_accounts_page()
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Main Facebook")
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.add_button.click()

    page.account_list.setCurrentRow(0)

    with qtbot.waitSignal(page.accounts_changed):
        page.remove_button.click()


@pytest.mark.parametrize(
    "error_type",
    [AccountStorageError, OSError],
)
def test_account_add_storage_failure_emits_safe_notification(
    qtbot,
    monkeypatch,
    error_type,
) -> None:
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    def fail_add(_account):
        raise error_type("Sensitive storage failure: secret-token")

    monkeypatch.setattr(repository, "add", fail_add)

    page.account_form.name_input.setText("Facebook Test")
    select_platform(page, PublishingDestination.FACEBOOK)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_form.add_button.click()

    assert repository.all() == ()
    assert page.account_list.count() == 0
    assert page.account_status.property("status") == "error"

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == "Account creation failed"
    assert notification.message == (
        "The account creation did not complete successfully."
    )
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert "secret-token" not in page.account_status.text()


@pytest.mark.parametrize(
    "error_type",
    [AccountStorageError, OSError],
)
def test_account_remove_storage_failure_emits_safe_notification(
    qtbot,
    monkeypatch,
    error_type,
) -> None:
    repository = InMemoryAccountRepository()

    account = Account(
        name="Facebook Test",
        destination=PublishingDestination.FACEBOOK,
    )
    repository.add(account)

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
    )
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    def fail_remove(_account):
        raise error_type("Sensitive storage failure: secret-token")

    monkeypatch.setattr(repository, "remove", fail_remove)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.remove_button.click()

    assert repository.all() == (account,)
    assert page.account_list.count() == 1
    assert page.account_status.property("status") == "error"

    assert len(received) == 1

    notification = received[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == "Account removal failed"
    assert notification.message == (
        "The account removal did not complete successfully."
    )
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert "secret-token" not in page.account_status.text()
