from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.errors import (
    InvalidAccountError,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.models.account import Account
from .helpers import FakeCredentialStore, create_page, select_discovered_page, create_facebook_account


def test_failed_facebook_token_save_and_account_rollback_reports_error(
    qtbot,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    store.fail_save = True

    page, repository = create_page(store)
    qtbot.addWidget(page)

    def fail_remove(_account: Account) -> None:
        raise OSError("Simulated account storage write failure")

    monkeypatch.setattr(repository, "remove", fail_remove)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    create_facebook_account(page)

    assert len(repository.all()) == 1
    assert store.secrets == {}
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account creation incomplete'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_failed_facebook_token_save_does_not_leave_new_account(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    page.account_form.name_input.setText("Facebook Test")
    page.account_form.destination_input.setCurrentIndex(
        page.account_form.destination_input.findData(
            PublishingDestination.FACEBOOK
        )
    )

    select_discovered_page(page)

    store.fail_save = True

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.account_form.add_button.click()

    assert repository.all() == ()
    assert store.secrets == {}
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


def test_failed_account_update_restores_previous_facebook_token(
    qtbot,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    page.account_form.facebook_page_id_input.setText("999")

    def fail_update(_current, _updated) -> None:
        raise InvalidAccountError("Simulated account update failure")

    monkeypatch.setattr(page._update_account, "execute", fail_update)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.ERROR
    assert notification.title == 'Account update failed'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_failed_replacement_page_token_save_preserves_original_account(
    qtbot,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    select_discovered_page(
        page,
        page_id="456",
        page_name="Second Page",
        token="replacement-page-token",
    )

    store.fail_save = True
    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"


def test_failed_account_update_restores_original_token_after_replacement(
    qtbot,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    page.account_list.setCurrentRow(0)
    select_discovered_page(
        page,
        page_id="456",
        page_name="Second Page",
        token="replacement-page-token",
    )

    def fail_update(_current, _updated) -> None:
        raise InvalidAccountError("Simulated account update failure")

    monkeypatch.setattr(page._update_account, "execute", fail_update)

    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert store.secrets[key] == "secret-page-token"
    assert page.account_status.property("status") == "error"


def test_failed_account_update_removes_new_token_when_none_existed(
    qtbot,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository = create_page(store)
    qtbot.addWidget(page)

    create_facebook_account(page)

    original = repository.all()[0]
    key = FacebookCredentialKeys.page_access_token(original)

    # Simulate an existing account without stored credentials.
    del store.secrets[key]

    page.account_list.setCurrentRow(0)
    select_discovered_page(
        page,
        page_id="456",
        page_name="Second Page",
        token="replacement-page-token",
    )

    def fail_update(_current, _updated) -> None:
        raise InvalidAccountError("Simulated account update failure")

    monkeypatch.setattr(page._update_account, "execute", fail_update)

    page.update_button.click()

    unchanged = repository.all()[0]

    assert unchanged.id == original.id
    assert unchanged.facebook_config.page_id == "123"
    assert key not in store.secrets
    assert page.account_status.property("status") == "error"
