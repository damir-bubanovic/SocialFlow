from unittest.mock import Mock
import pytest


from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.models.connection_status import ConnectionStatus
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)


from ..helpers import InMemoryAccountRepository


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
@pytest.mark.parametrize(
    "context_state",
    [
        "unchanged",
        "removed",
        "converted",
        "selection_changed",
        "wrong_provider",
        "no_active_verification",
    ],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_verification_inline_status_respects_account_context(
    qtbot,
    destination,
    context_state,
    signal_kind,
) -> None:
    """Inline verification status must belong to the selected account."""
    repository = InMemoryAccountRepository()

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=Mock(
            spec=ConnectionVerifier
        ),
        facebook_connection_verifier=Mock(
            spec=FacebookConnectionVerifier
        ),
        instagram_connection_verifier=Mock(
            spec=InstagramConnectionVerifier
        ),
    )
    qtbot.addWidget(page)

    controllers = {
        PublishingDestination.WORDPRESS:
            page._verification_controller,
        PublishingDestination.FACEBOOK:
            page._facebook_verification_controller,
        PublishingDestination.INSTAGRAM:
            page._instagram_verification_controller,
    }

    other_destination = next(
        candidate
        for candidate in controllers
        if candidate != destination
    )

    original = Account(
        name="Original account",
        destination=destination,
    )
    other = Account(
        name="Other account",
        destination=other_destination,
    )

    repository.add(original)
    repository.add(other)

    page._refresh_accounts()
    page.account_list.setCurrentRow(0)

    active_controller = controllers[destination]
    assert active_controller is not None

    active_controller.start = Mock()

    if context_state != "no_active_verification":
        page._handle_verify_connection()

        active_controller.start.assert_called_once_with(original)

        assert page._active_verification_account_id == original.id
        assert page._active_verification_destination == destination

    else:
        active_controller.start.assert_not_called()

        assert page._active_verification_account_id is None
        assert page._active_verification_destination is None

    emitting_controller = active_controller

    if context_state == "removed":
        repository.remove(original)

    elif context_state == "converted":
        converted = Account(
            name="Converted account",
            destination=other_destination,
            id=original.id,
        )
        repository.update(original, converted)

    elif context_state == "selection_changed":
        page.account_list.setCurrentRow(1)

        assert page.account_list.selected_account() == other

    elif context_state == "wrong_provider":
        emitting_controller = controllers[other_destination]

    assert emitting_controller is not None

    # Establish an existing status that stale signals must not overwrite.
    page.account_status.show_info("Existing account status.")

    previous_text = page.account_status.text()
    previous_status = page.account_status.property("status")

    provider_name = {
        PublishingDestination.WORDPRESS: "WordPress",
        PublishingDestination.FACEBOOK: "Facebook",
        PublishingDestination.INSTAGRAM: "Instagram",
    }[destination]

    secret = "sensitive-verification-credential-123"

    message = f"Verification details containing {secret}"

    if signal_kind == "worker_error":
        emitting_controller.error_occurred.emit(message)

        expected_status = "error"
        expected_message = (
            "An unexpected error occurred while verifying "
            f"the {provider_name} account connection."
        )

    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        emitting_controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message=message,
            )
        )

        expected_status = (
            "success"
            if signal_kind == "success"
            else "error"
        )

        expected_message = (
            f"The {provider_name} account connection is working."
            if signal_kind == "success"
            else (
                f"The {provider_name} account connection "
                "could not be verified."
            )
        )

        if (
                destination is PublishingDestination.FACEBOOK
                and status is ConnectionStatus.INVALID_CREDENTIALS
        ):
            expected_message = (
                "Facebook Page access token is missing, expired or invalid, "
                "or the required permissions are unavailable. "
                "In Accounts, use a fresh user access token to discover "
                "and select the Page, then save changes."
            )

        elif (
                destination is PublishingDestination.INSTAGRAM
                and status is ConnectionStatus.INVALID_CREDENTIALS
        ):
            expected_message = (
                "Instagram access token is missing, expired or invalid, "
                "or the required permissions are unavailable. "
                "In Accounts, enter a valid Instagram access token "
                "obtained through Facebook Login, save changes "
                "and verify again."
            )

    if context_state == "unchanged":
        assert secret not in page.account_status.text()
        assert page.account_status.text() == expected_message
        assert (
                page.account_status.property("status")
                == expected_status
        )

    else:
        assert page.account_status.text() == previous_text
        assert (
            page.account_status.property("status")
            == previous_status
        )
