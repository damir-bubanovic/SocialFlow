"""Verify structural controller substitution in account verification."""

from unittest.mock import Mock

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page.verification import (
    VerificationCoordinator,
)
from socialflow.modules.accounts.views.accounts_page.verification_controller import (
    VerificationController,
)


class FakeVerificationController:
    """Implement the verification contract without Qt or provider inheritance."""

    def __init__(self) -> None:
        self.started_accounts: list[Account] = []
        self._running = False

    @property
    def is_running(self) -> bool:
        return self._running

    def start(self, account: Account) -> None:
        self.started_accounts.append(account)
        self._running = True

    def complete(self) -> None:
        self._running = False


DESTINATIONS = (
    PublishingDestination.WORDPRESS,
    PublishingDestination.FACEBOOK,
    PublishingDestination.INSTAGRAM,
)


@pytest.fixture
def context():
    controllers: dict[
        PublishingDestination, VerificationController | None
    ] = {
        destination: FakeVerificationController()
        for destination in DESTINATIONS
    }

    account_list = Mock()
    account_status = Mock()
    verify_button = Mock()
    finished = Mock()
    update_buttons = Mock()

    coordinator = VerificationCoordinator(
        account_list=account_list,
        account_status=account_status,
        list_accounts=Mock(),
        verify_button=verify_button,
        wordpress_controller=lambda: controllers[
            PublishingDestination.WORDPRESS
        ],
        facebook_controller=lambda: controllers[
            PublishingDestination.FACEBOOK
        ],
        instagram_controller=lambda: controllers[
            PublishingDestination.INSTAGRAM
        ],
        notify=Mock(),
        finished=finished,
        update_buttons=update_buttons,
        page_is_running=lambda: coordinator.verification_is_running,
    )

    return (
        coordinator,
        controllers,
        account_list,
        verify_button,
        finished,
        update_buttons,
    )


def select_account(account_list, destination):
    account = Mock(spec=Account)
    account.id = object()
    account.destination = destination
    account_list.selected_account.return_value = account
    return account


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_structural_controller_starts_selected_account(
    context, destination
):
    coordinator, controllers, account_list, button, _, _ = context
    account = select_account(account_list, destination)

    coordinator.handle_verify_connection()

    assert controllers[destination].started_accounts == [account]

    for other in DESTINATIONS:
        if other != destination:
            assert controllers[other].started_accounts == []

    button.setEnabled.assert_called_once_with(False)

    assert coordinator.active_verification_account is account
    assert coordinator.active_verification_account_id == account.id
    assert coordinator.active_verification_destination == destination
    assert coordinator.verification_is_running is True


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_missing_structural_controller_does_not_start(
    context, destination
):
    coordinator, controllers, account_list, button, _, _ = context
    select_account(account_list, destination)

    controllers[destination] = None

    coordinator.handle_verify_connection()

    button.setEnabled.assert_not_called()
    assert coordinator.active_verification_account is None
    assert coordinator.verification_is_running is False


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_controller_resolution_remains_dynamic(
    context, destination
):
    coordinator, controllers, account_list, _, _, _ = context
    account = select_account(account_list, destination)

    original = controllers[destination]
    replacement = FakeVerificationController()
    controllers[destination] = replacement

    coordinator.handle_verify_connection()

    assert original.started_accounts == []
    assert replacement.started_accounts == [account]


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_running_state_uses_structural_contract(
    context, destination
):
    coordinator, controllers, account_list, _, _, _ = context
    account = select_account(account_list, destination)

    assert coordinator.verification_is_running is False

    controller = controllers[destination]
    controller.start(account)

    assert coordinator.verification_is_running is True

    controller.complete()

    assert coordinator.verification_is_running is False


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_active_controller_prevents_overlapping_verification(
    context, destination
):
    coordinator, controllers, account_list, button, _, _ = context
    account = select_account(account_list, destination)

    coordinator.handle_verify_connection()
    coordinator.handle_verify_connection()

    assert controllers[destination].started_accounts == [account]
    button.setEnabled.assert_called_once_with(False)


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_completion_preserves_coordinator_lifecycle(
    context, destination
):
    (
        coordinator,
        controllers,
        account_list,
        _,
        finished,
        update_buttons,
    ) = context

    select_account(account_list, destination)

    coordinator.handle_verify_connection()

    controllers[destination].complete()
    coordinator.handle_verification_finished(destination)

    assert coordinator.active_verification_account is None
    assert coordinator.active_verification_account_id is None
    assert coordinator.active_verification_destination is None
    assert coordinator.verification_is_running is False

    update_buttons.assert_called_once_with()
    finished.assert_called_once_with()


@pytest.mark.parametrize("destination", DESTINATIONS)
def test_other_provider_cannot_complete_active_verification(
    context, destination
):
    (
        coordinator,
        controllers,
        account_list,
        _,
        finished,
        update_buttons,
    ) = context

    account = select_account(account_list, destination)

    coordinator.handle_verify_connection()

    other = next(
        item for item in DESTINATIONS
        if item != destination
    )

    coordinator.handle_verification_finished(other)

    assert coordinator.active_verification_account is account
    assert coordinator.active_verification_destination == destination
    assert coordinator.verification_is_running is True

    finished.assert_not_called()
    update_buttons.assert_not_called()


def test_no_selected_account_does_not_start_controller(context):
    coordinator, controllers, account_list, button, _, _ = context

    account_list.selected_account.return_value = None

    coordinator.handle_verify_connection()

    assert all(
        controller.started_accounts == []
        for controller in controllers.values()
    )

    button.setEnabled.assert_not_called()


def test_all_controllers_can_be_absent(context):
    coordinator, controllers, _, _, _, _ = context

    for destination in DESTINATIONS:
        controllers[destination] = None

    assert coordinator.verification_is_running is False

@pytest.fixture
def availability_context():
    """Compose verification with independently replaceable controllers."""
    controllers: dict[
        PublishingDestination,
        FakeVerificationController | None,
    ] = {
        PublishingDestination.WORDPRESS: FakeVerificationController(),
        PublishingDestination.FACEBOOK: FakeVerificationController(),
        PublishingDestination.INSTAGRAM: FakeVerificationController(),
    }

    account_list = Mock()
    account_status = Mock()
    verify_button = Mock()
    list_accounts = Mock()
    notify = Mock()
    finished = Mock()
    update_buttons = Mock()
    page_is_running = Mock(return_value=False)

    coordinator = VerificationCoordinator(
        account_list=account_list,
        account_status=account_status,
        list_accounts=list_accounts,
        verify_button=verify_button,
        wordpress_controller=lambda: controllers[
            PublishingDestination.WORDPRESS
        ],
        facebook_controller=lambda: controllers[
            PublishingDestination.FACEBOOK
        ],
        instagram_controller=lambda: controllers[
            PublishingDestination.INSTAGRAM
        ],
        notify=notify,
        finished=finished,
        update_buttons=update_buttons,
        page_is_running=page_is_running,
    )

    return coordinator, controllers, (
        account_list,
        account_status,
        verify_button,
        list_accounts,
        notify,
        finished,
        update_buttons,
        page_is_running,
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_reports_existing_controller(
    availability_context,
    destination,
):
    coordinator, _, _ = availability_context

    assert coordinator.can_verify(destination) is True


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_reports_missing_controller(
    availability_context,
    destination,
):
    coordinator, controllers, _ = availability_context

    controllers[destination] = None

    assert coordinator.can_verify(destination) is False


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_resolves_current_controller(
    availability_context,
    destination,
):
    coordinator, controllers, _ = availability_context

    assert coordinator.can_verify(destination) is True

    controllers[destination] = None

    assert coordinator.can_verify(destination) is False

    controllers[destination] = FakeVerificationController()

    assert coordinator.can_verify(destination) is True


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_is_provider_specific(
    availability_context,
    destination,
):
    coordinator, controllers, _ = availability_context

    controllers[destination] = None

    for provider in controllers:
        assert coordinator.can_verify(provider) is (
            provider != destination
        )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_is_independent_of_running_state(
    availability_context,
    destination,
):
    coordinator, controllers, dependencies = availability_context

    controller = controllers[destination]

    assert controller is not None

    account = Mock(spec=Account)
    account.destination = destination

    controller.start(account)

    assert coordinator.verification_is_running is True

    dependencies[-1].return_value = True

    assert coordinator.can_verify(destination) is True

    controller.complete()

    assert coordinator.verification_is_running is False
    assert coordinator.can_verify(destination) is True


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_availability_does_not_start_verification_or_touch_ui(
    availability_context,
    destination,
):
    coordinator, controllers, dependencies = availability_context

    for dependency in dependencies:
        dependency.reset_mock()

    assert coordinator.can_verify(destination) is True

    for controller in controllers.values():
        assert controller is not None
        assert controller.started_accounts == []
        assert controller.is_running is False

    for dependency in dependencies:
        assert dependency.mock_calls == []


@pytest.mark.parametrize(
    "destination",
    [None, object(), "unsupported-provider"],
)
def test_availability_rejects_unsupported_destination(
    availability_context,
    destination,
):
    coordinator, controllers, _ = availability_context

    assert coordinator.can_verify(destination) is False

    for controller in controllers.values():
        assert controller is not None
        assert controller.started_accounts == []


def test_availability_when_all_controllers_are_missing(
    availability_context,
):
    coordinator, controllers, _ = availability_context

    for destination in controllers:
        controllers[destination] = None

    for destination in controllers:
        assert coordinator.can_verify(destination) is False
