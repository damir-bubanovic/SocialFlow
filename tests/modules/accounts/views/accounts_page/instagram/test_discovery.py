from threading import Event
from typing import NoReturn
from unittest.mock import Mock

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.repositories.in_memory_account_repository import (
    InMemoryAccountRepository,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


USER_TOKEN = "secret-user-token"
PAGE_TOKEN = "secret-page-token"


def create_discovered_accounts() -> list[DiscoveredInstagramAccount]:
    return [
        DiscoveredInstagramAccount(
            instagram_user_id="987654321",
            username="test_instagram",
            facebook_page_id="123456789",
            facebook_page_name="Test Page",
            access_token=PAGE_TOKEN,
        )
    ]


def create_page(
    service=None,
    accounts: tuple[Account, ...] = (),
) -> AccountsPage:
    repository = InMemoryAccountRepository()

    for account in accounts:
        repository.add(account)

    return AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        instagram_account_discovery_service=service,
    )


def select_platform(
    page: AccountsPage,
    destination: PublishingDestination,
) -> None:
    selector = page.account_form.destination_input

    selector.setCurrentIndex(
        selector.findData(destination)
    )


@pytest.mark.parametrize("has_accounts", [True, False])
def test_instagram_discovery_populates_choices(
    qtbot,
    has_accounts: bool,
) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    service.discover.return_value = (
        create_discovered_accounts()
        if has_accounts
        else []
    )

    page = create_page(service)
    qtbot.addWidget(page)

    select_platform(
        page,
        PublishingDestination.INSTAGRAM,
    )

    form = page.account_form
    form.instagram_user_token_input.setText(USER_TOKEN)

    received = []
    page.notification_requested.connect(received.append)

    controller = page._instagram_discovery_controller

    assert controller is not None

    try:
        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            form.instagram_discover_button.click()

        service.discover.assert_called_once_with(USER_TOKEN)

        assert len(received) == 2

        assert (
            received[0].severity
            == NotificationSeverity.PROGRESS
        )

        assert form.instagram_discover_button.isEnabled()

        assert form.instagram_user_id_input.text() == ""
        assert form.instagram_username_input.text() == ""
        assert form.instagram_access_token() == ""

        if has_accounts:
            assert (
                received[1].severity
                == NotificationSeverity.SUCCESS
            )

            assert form.instagram_account_selector.count() == 2
            assert form.instagram_account_selector.isEnabled()

            form.instagram_account_selector.setCurrentIndex(1)

            assert form.instagram_user_id_input.text() == "987654321"
            assert form.instagram_username_input.text() == "test_instagram"
            assert form.instagram_access_token() == PAGE_TOKEN

        else:
            assert (
                received[1].severity
                == NotificationSeverity.WARNING
            )

            assert form.instagram_account_selector.count() == 1
            assert not form.instagram_account_selector.isEnabled()

        assert all(
            USER_TOKEN not in notification.message
            and PAGE_TOKEN not in notification.message
            for notification in received
        )

    finally:
        page.shutdown()


def test_instagram_discovery_error_is_sanitized(qtbot) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    service.discover.side_effect = InstagramApiError(
        message="Sensitive diagnostic: " + USER_TOKEN,
        code=190,
    )

    page = create_page(service)
    qtbot.addWidget(page)

    select_platform(
        page,
        PublishingDestination.INSTAGRAM,
    )

    received = []
    page.notification_requested.connect(received.append)

    form = page.account_form
    form.instagram_user_token_input.setText(USER_TOKEN)

    controller = page._instagram_discovery_controller

    assert controller is not None

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            form.instagram_discover_button.click()

        assert len(received) == 2

        notification = received[1]

        assert notification.severity == NotificationSeverity.ERROR

        assert notification.title == (
            "Instagram account discovery failed"
        )

        assert notification.source == "accounts"
        assert notification.technical_details is None

        assert USER_TOKEN not in notification.message
        assert USER_TOKEN not in page.account_status.text()

        assert notification.message in page.account_status.text()

        assert form.instagram_discover_button.isEnabled()
        assert not form.instagram_account_selector.isEnabled()

    finally:
        page.shutdown()


def test_instagram_discovery_without_service(qtbot) -> None:
    page = create_page()
    qtbot.addWidget(page)

    select_platform(
        page,
        PublishingDestination.INSTAGRAM,
    )

    received = []
    page.notification_requested.connect(received.append)

    form = page.account_form

    form.instagram_user_token_input.setText(USER_TOKEN)
    form.instagram_discover_button.click()

    assert page._instagram_discovery_controller is None
    assert form.instagram_discover_button.isEnabled()

    assert len(received) == 1
    assert received[0].severity == NotificationSeverity.ERROR

    assert USER_TOKEN not in received[0].message


@pytest.mark.parametrize("fails", [False, True])
@pytest.mark.parametrize(
    "context_change",
    ["platform", "account", "user-token"],
)
def test_instagram_discovery_ignores_stale_outcomes(
    qtbot,
    fails: bool,
    context_change: str,
) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    started = Event()
    release = Event()

    def discover(
            _token: str,
    ) -> list[DiscoveredInstagramAccount]:
        started.set()

        if not release.wait(timeout=3):
            raise TimeoutError("Test worker was not released.")

        if fails:
            raise InstagramApiError(
                message="Sensitive diagnostic: " + USER_TOKEN,
                code=190,
            )

        return create_discovered_accounts()

    service.discover.side_effect = discover

    accounts = (
        Account(
            name="First Instagram account",
            destination=PublishingDestination.INSTAGRAM,
            instagram_config=InstagramAccountConfig(
                instagram_user_id="111",
                username="first_account",
            ),
        ),
        Account(
            name="Second Instagram account",
            destination=PublishingDestination.INSTAGRAM,
            instagram_config=InstagramAccountConfig(
                instagram_user_id="222",
                username="second_account",
            ),
        ),
    )

    page = create_page(service, accounts)
    qtbot.addWidget(page)

    page.account_list.setCurrentRow(0)

    form = page.account_form
    form.instagram_user_token_input.setText(USER_TOKEN)

    controller = page._instagram_discovery_controller

    assert controller is not None

    received = []
    page.notification_requested.connect(received.append)

    try:
        form.instagram_discover_button.click()

        assert started.wait(timeout=2)

        if context_change == "platform":
            select_platform(
                page,
                PublishingDestination.FACEBOOK,
            )

            select_platform(
                page,
                PublishingDestination.INSTAGRAM,
            )

        elif context_change == "account":
            page.account_list.setCurrentRow(1)

        else:
            form.instagram_user_token_input.setText(
                "different-user-token"
            )

        assert not form.instagram_discover_button.isEnabled()

        page.account_status.show_info(
            "Current account feedback."
        )

        outcome_signal = (
            controller.error_occurred
            if fails
            else controller.result_ready
        )

        with qtbot.waitSignals(
            [outcome_signal, controller.finished],
            timeout=3000,
            order="strict",
        ):
            release.set()

        # Only the original progress notification is permitted.
        assert len(received) == 1

        assert (
            received[0].severity
            == NotificationSeverity.PROGRESS
        )

        assert form.instagram_account_selector.count() == 1
        assert not form.instagram_account_selector.isEnabled()

        assert "Current account feedback." in page.account_status.text()

        assert form.instagram_discover_button.isEnabled()

        assert form.instagram_access_token() == ""

        if context_change == "account":
            assert form.instagram_user_id_input.text() == "222"

    finally:
        release.set()
        page.shutdown()


def test_discovery_preserves_newer_inline_feedback(qtbot) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    started = Event()
    release = Event()

    def discover(_token: str) -> NoReturn:
        started.set()

        if not release.wait(timeout=3):
            raise TimeoutError("Test worker was not released.")

        raise InstagramApiError(
            message="Authentication failed.",
            code=190,
        )

    service.discover.side_effect = discover

    page = create_page(service)
    qtbot.addWidget(page)

    select_platform(
        page,
        PublishingDestination.INSTAGRAM,
    )

    received = []
    page.notification_requested.connect(received.append)

    form = page.account_form

    form.instagram_user_token_input.setText(USER_TOKEN)

    controller = page._instagram_discovery_controller

    assert controller is not None

    try:
        form.instagram_discover_button.click()

        assert started.wait(timeout=2)

        page.account_status.show_info(
            "Newer account operation feedback."
        )

        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            release.set()

        assert len(received) == 2

        assert received[1].severity == NotificationSeverity.ERROR

        assert (
            "Newer account operation feedback."
            in page.account_status.text()
        )

    finally:
        release.set()
        page.shutdown()