import pytest
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.facebook.models.discovered_facebook_page import (
    DiscoveredFacebookPage,
)
from socialflow.modules.facebook.models.facebook_page import FacebookPage
from .helpers import FakeCredentialStore, create_page_with_conversion_cleanup, select_platform, create_instagram_account


def test_gui_conversion_deletes_instagram_token_and_clears_journal(
    qtbot,
    tmp_path,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    create_instagram_account(page)
    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Converted Facebook Account")
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    converted = repository.all()[0]

    assert converted.id == original.id
    assert converted.destination == PublishingDestination.FACEBOOK
    assert key not in store.secrets
    assert journal.all() == ()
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


def test_gui_conversion_retains_journal_when_token_deletion_fails(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    create_instagram_account(page)
    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    def fail_delete(_key: str) -> None:
        raise OSError("Simulated credential deletion failure")

    monkeypatch.setattr(store, "delete", fail_delete)

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Converted Facebook Account")
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    assert repository.all()[0].destination == PublishingDestination.FACEBOOK
    assert store.secrets[key] == "original-secret-token"
    assert set(journal.all()) == {
        InstagramCredentialKeys.access_token(original),
        InstagramCredentialKeys.user_access_token(original),
        key,
    }
    assert page.account_status.property("status") == "error"

    assert len(received) == 1
    notification = received[0]
    assert notification.severity == NotificationSeverity.WARNING
    assert notification.title == 'Account updated with cleanup warning'
    assert notification.source == "accounts"
    assert notification.technical_details is None
    assert notification.message.strip()
    assert "secret-token" not in notification.message
    assert "secret-page-token" not in notification.message
    assert "application-password" not in notification.message
    assert "Simulated" not in notification.message


def test_gui_conversion_preserves_instagram_token_when_update_fails(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    create_instagram_account(page)
    original = repository.all()[0]
    key = InstagramCredentialKeys.identity_bound_access_token(original)

    from socialflow.modules.accounts.services.errors import (
        InvalidAccountError,
    )

    def fail_update(_current, _updated) -> None:
        raise InvalidAccountError("Simulated account update failure")

    monkeypatch.setattr(repository, "update", fail_update)

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Converted Facebook Account")
    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    # The failed conversion leaves the Instagram account unchanged.
    assert repository.all() == (original,)

    # Its original credential remains available.
    assert store.secrets[key] == "original-secret-token"

    # The service verified that conversion did not occur, so no
    # pending credential cleanup is necessary.
    assert journal.all() == ()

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


def test_gui_conversion_rolls_back_facebook_token_when_journal_write_fails(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    instagram_key = InstagramCredentialKeys.identity_bound_access_token(original)
    facebook_key = f"facebook:{original.id}:page_access_token"

    def fail_journal_add(_key: str) -> None:
        raise OSError("Simulated cleanup journal write failure")

    monkeypatch.setattr(journal, "add", fail_journal_add)

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Converted Facebook Account")

    page.account_form.set_discovered_facebook_pages(
        [
            DiscoveredFacebookPage(
                page=FacebookPage(
                    id="123",
                    name="Selected Facebook Page",
                ),
                access_token="replacement-facebook-token",
            )
        ]
    )
    page.account_form.facebook_page_selector.setCurrentIndex(1)

    page.update_button.click()

    # The failed journal write must prevent account conversion.
    assert repository.all() == (original,)

    # The original Instagram token must remain available.
    assert store.secrets[instagram_key] == "original-secret-token"

    # The newly saved Facebook token must be rolled back.
    assert facebook_key not in store.secrets

    # No cleanup intent was successfully persisted.
    assert journal.all() == ()

    # The GUI must report the failed operation.
    assert page.account_status.property("status") == "error"


def test_gui_conversion_preserves_facebook_token_when_update_persists_then_fails(
    qtbot,
    tmp_path,
    monkeypatch,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    create_instagram_account(page)

    original = repository.all()[0]
    instagram_key = InstagramCredentialKeys.identity_bound_access_token(original)
    facebook_key = f"facebook:{original.id}:page_access_token"

    # Allow the real update to persist metadata before simulating
    # a failure reported to the conversion coordinator.
    update_service = page._update_account
    original_execute = update_service.execute

    def persist_then_fail(current, updated) -> None:
        original_execute(current, updated)
        raise OSError("Simulated failure after account persistence")

    monkeypatch.setattr(
        update_service,
        "execute",
        persist_then_fail,
    )

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.FACEBOOK)
    page.account_form.name_input.setText("Converted Facebook Account")

    page.account_form.set_discovered_facebook_pages(
        [
            DiscoveredFacebookPage(
                page=FacebookPage(
                    id="123",
                    name="Selected Facebook Page",
                ),
                access_token="replacement-facebook-token",
            )
        ]
    )
    page.account_form.facebook_page_selector.setCurrentIndex(1)

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    page.update_button.click()

    # Metadata was persisted before the simulated failure.
    persisted = repository.all()[0]
    assert persisted.id == original.id
    assert persisted.destination == PublishingDestination.FACEBOOK
    assert persisted.facebook_config.page_id == "123"

    # The replacement Facebook token belongs to the persisted account.
    assert store.secrets[facebook_key] == "replacement-facebook-token"

    # Instagram cleanup was interrupted, so its original token
    # and pending cleanup intent must remain for startup recovery.
    assert store.secrets[instagram_key] == "original-secret-token"
    assert set(journal.all()) == {
        InstagramCredentialKeys.access_token(original),
        InstagramCredentialKeys.user_access_token(original),
        instagram_key,
    }

    # The GUI reports the failure rather than claiming success.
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



@pytest.mark.parametrize(
    "user_id",
    ["", "me", "123:456", "１２３"],
)
def test_invalid_instagram_conversion_preserves_facebook_credentials(
    qtbot,
    tmp_path,
    user_id: str,
) -> None:
    store = FakeCredentialStore()
    page, repository, journal = create_page_with_conversion_cleanup(
        store,
        tmp_path,
    )
    qtbot.addWidget(page)

    select_platform(page, PublishingDestination.FACEBOOK)

    form = page.account_form
    form.name_input.setText("Facebook Account")
    form.facebook_user_token_input.setText("original-user-token")

    form.set_discovered_facebook_pages(
        [
            DiscoveredFacebookPage(
                page=FacebookPage(
                    id="12345",
                    name="Original Facebook Page",
                ),
                access_token="original-page-token",
            )
        ]
    )
    form.facebook_page_selector.setCurrentIndex(1)
    form.add_button.click()

    original = repository.all()[0]

    original_secrets = {
        f"facebook:{original.id}:page_access_token":
            "original-page-token",
        f"facebook:{original.id}:user_access_token":
            "original-user-token",
    }

    assert store.secrets == original_secrets

    page.account_list.setCurrentRow(0)
    select_platform(page, PublishingDestination.INSTAGRAM)

    form.instagram_user_id_input.setText(user_id)
    form.instagram_access_token_input.setText(
        "replacement-instagram-token"
    )
    form.instagram_user_token_input.setText(
        "replacement-discovery-token"
    )

    page.update_button.click()

    assert repository.all() == (original,)
    assert store.secrets == original_secrets
    assert journal.all() == ()
    assert page.account_status.property("status") == "error"
    assert form.instagram_access_token_input.text() == ""
    assert form.instagram_user_token_input.text() == ""