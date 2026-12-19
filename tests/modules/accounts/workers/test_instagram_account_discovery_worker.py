from unittest.mock import Mock

import pytest

from socialflow.modules.accounts.workers.instagram_account_discovery_worker import (
    InstagramAccountDiscoveryWorker,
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


def create_account() -> DiscoveredInstagramAccount:
    return DiscoveredInstagramAccount(
        instagram_user_id="987654321",
        username="test_instagram",
        facebook_page_id="123456789",
        facebook_page_name="Test Page",
        access_token="sensitive-page-token",
    )


@pytest.mark.parametrize("has_accounts", [True, False])
def test_worker_emits_discovery_result(
    qtbot,
    has_accounts: bool,
) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    accounts = [create_account()] if has_accounts else []
    service.discover.return_value = accounts

    worker = InstagramAccountDiscoveryWorker(
        service,
        USER_TOKEN,
    )

    with (
        qtbot.waitSignal(worker.finished, timeout=1000) as signal,
        qtbot.assertNotEmitted(worker.failed),
    ):
        worker.run()

    assert signal.args == [accounts]
    assert worker._user_access_token == ""

    service.discover.assert_called_once_with(USER_TOKEN)


@pytest.mark.parametrize("code", [190, 10, 200])
def test_worker_reports_api_error_safely(
    qtbot,
    caplog,
    code: int,
) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    service.discover.side_effect = InstagramApiError(
        message="Sensitive diagnostic: " + USER_TOKEN,
        status_code=400,
        code=code,
    )

    worker = InstagramAccountDiscoveryWorker(
        service,
        USER_TOKEN,
    )

    with (
        qtbot.waitSignal(worker.failed, timeout=1000) as signal,
        qtbot.assertNotEmitted(worker.finished),
    ):
        worker.run()

    assert signal.args == [
        "Could not discover Instagram accounts. "
        "Check your Meta User Access Token and permissions."
    ]

    assert USER_TOKEN not in signal.args[0]
    assert worker._user_access_token == ""

    assert "Instagram account discovery failed" in caplog.text
    assert "InstagramApiError" in caplog.text
    assert USER_TOKEN not in caplog.text
    assert "Sensitive diagnostic:" not in caplog.text
    assert "Traceback" not in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )


def test_worker_reports_unexpected_error_safely(
    qtbot,
    caplog,
) -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    service.discover.side_effect = RuntimeError(
        "Sensitive internal diagnostic: " + USER_TOKEN
    )

    worker = InstagramAccountDiscoveryWorker(
        service,
        USER_TOKEN,
    )

    with (
        qtbot.waitSignal(worker.failed, timeout=1000) as signal,
        qtbot.assertNotEmitted(worker.finished),
    ):
        worker.run()

    assert signal.args == [
        "Instagram account discovery failed unexpectedly."
    ]

    assert worker._user_access_token == ""
    assert USER_TOKEN not in signal.args[0]
    assert USER_TOKEN not in caplog.text

    assert (
        "Unexpected Instagram account discovery failure"
        in caplog.text
    )

    assert "RuntimeError" in caplog.text

    assert all(
        record.exc_info is None
        for record in caplog.records
    )


def test_worker_does_not_expose_token_in_repr() -> None:
    service = Mock(spec=InstagramAccountDiscoveryService)

    worker = InstagramAccountDiscoveryWorker(
        service,
        USER_TOKEN,
    )

    assert USER_TOKEN not in repr(worker)