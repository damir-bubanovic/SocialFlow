from threading import Event
from unittest.mock import Mock

import pytest

from socialflow.modules.accounts.controllers.instagram_account_discovery_controller import (
    InstagramAccountDiscoveryController,
)
from socialflow.modules.instagram.api.instagram_api_error import (
    InstagramApiError,
)
from socialflow.modules.instagram.models.discovered_instagram_account import (
    DiscoveredInstagramAccount,
)
from socialflow.modules.instagram.services.instagram_account_discovery_service import (
    InstagramAccountDiscoveryService,
)


USER_TOKEN = "sensitive-user-token"


def create_service() -> Mock:
    return Mock(spec=InstagramAccountDiscoveryService)


def create_accounts() -> list[DiscoveredInstagramAccount]:
    return [
        DiscoveredInstagramAccount(
            instagram_user_id="987654321",
            username="test_instagram",
            facebook_page_id="123456789",
            facebook_page_name="Test Page",
            access_token="sensitive-page-token",
        )
    ]


@pytest.mark.parametrize("has_accounts", [True, False])
def test_controller_emits_discovery_result(
    qtbot,
    has_accounts: bool,
) -> None:
    service = create_service()

    accounts = create_accounts() if has_accounts else []
    service.discover.return_value = accounts

    controller = InstagramAccountDiscoveryController(service)

    listener = Mock()
    controller.result_ready.connect(listener)

    try:
        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(USER_TOKEN)

        listener.assert_called_once_with(accounts)
        service.discover.assert_called_once_with(USER_TOKEN)

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()


@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (
            InstagramApiError(
                message="Sensitive diagnostic",
                code=190,
            ),
            "Could not discover Instagram accounts. "
            "Check your Meta User Access Token and permissions.",
        ),
        (
            RuntimeError("Sensitive diagnostic"),
            "Instagram account discovery failed unexpectedly.",
        ),
    ],
)
def test_controller_reports_discovery_error(
    qtbot,
    error: Exception,
    expected_message: str,
) -> None:
    service = create_service()
    service.discover.side_effect = error

    controller = InstagramAccountDiscoveryController(service)

    listener = Mock()
    controller.error_occurred.connect(listener)

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(USER_TOKEN)

        listener.assert_called_once_with(expected_message)

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        controller.shutdown()


def test_controller_prevents_concurrent_discovery(qtbot) -> None:
    service = create_service()

    started = Event()
    release = Event()

    def discover(_token: str) -> list:
        started.set()

        if not release.wait(timeout=3):
            raise TimeoutError("Test worker was not released.")

        return create_accounts()

    service.discover.side_effect = discover

    controller = InstagramAccountDiscoveryController(service)

    try:
        controller.start(USER_TOKEN)

        assert started.wait(timeout=2)
        assert controller.is_running

        controller.start("second-user-token")

        service.discover.assert_called_once_with(USER_TOKEN)

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            release.set()

        assert not controller.is_running
        assert controller._thread is None
        assert controller._worker is None

    finally:
        release.set()
        controller.shutdown()


def test_controller_can_retry_after_failure(qtbot) -> None:
    service = create_service()

    service.discover.side_effect = [
        InstagramApiError(
            message="Authentication failed.",
            code=190,
        ),
        create_accounts(),
    ]

    controller = InstagramAccountDiscoveryController(service)

    try:
        with qtbot.waitSignals(
            [controller.error_occurred, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(USER_TOKEN)

        assert not controller.is_running

        with qtbot.waitSignals(
            [controller.result_ready, controller.finished],
            timeout=3000,
            order="strict",
        ):
            controller.start(USER_TOKEN)

        assert service.discover.call_count == 2
        assert not controller.is_running

    finally:
        controller.shutdown()


def test_controller_shutdown_waits_for_discovery(qtbot) -> None:
    service = create_service()

    started = Event()
    release = Event()

    def discover(_token: str) -> list:
        started.set()

        if not release.wait(timeout=3):
            raise TimeoutError("Test worker was not released.")

        return create_accounts()

    service.discover.side_effect = discover

    controller = InstagramAccountDiscoveryController(service)

    try:
        controller.start(USER_TOKEN)

        assert started.wait(timeout=2)
        assert controller.is_running

        release.set()
        controller.shutdown()

        qtbot.waitUntil(
            lambda: not controller.is_running,
            timeout=3000,
        )

        assert controller._thread is None
        assert controller._worker is None

        controller.shutdown()

    finally:
        release.set()
        controller.shutdown()