from unittest.mock import Mock

import pytest

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)
from socialflow.application.notifications.notification import (
    Notification,
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
from socialflow.modules.accounts.models.connection_result import ConnectionResult
from socialflow.modules.accounts.models.connection_status import ConnectionStatus
from socialflow.modules.accounts.models.facebook_page_config import FacebookPageConfig
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.models.wordpress_connection_config import (
    WordPressConnectionConfig,
)
from socialflow.modules.accounts.services.add_account import AddAccount
from socialflow.modules.accounts.services.connection_verifier import (
    ConnectionVerifier,
)
from socialflow.modules.accounts.services.facebook_credential_keys import (
    FacebookCredentialKeys,
)
from socialflow.modules.accounts.services.instagram_credential_keys import (
    InstagramCredentialKeys,
)
from socialflow.modules.accounts.services.list_accounts import ListAccounts
from socialflow.modules.accounts.services.remove_account import RemoveAccount
from socialflow.modules.accounts.services.update_account import UpdateAccount
from socialflow.modules.accounts.services.wordpress_credential_keys import (
    WordPressCredentialKeys,
)
from socialflow.modules.accounts.views.accounts_page import AccountsPage
from socialflow.modules.facebook.auth.facebook_connection_verifier import (
    FacebookConnectionVerifier,
)
from socialflow.modules.instagram.auth.instagram_connection_verifier import (
    InstagramConnectionVerifier,
)

from ..helpers import InMemoryAccountRepository
from .credential_helpers import InMemoryCredentialStore


@pytest.mark.parametrize(
    "selection_action",
    [
        "switch_and_reselect",
        "switch_with_ordinary_feedback",
        "clear_with_ordinary_feedback",
        "reselect_with_ordinary_feedback",
    ],
)
@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
@pytest.mark.parametrize(
    "credential_scenario",
    ["unchanged", "unrelated"],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_verification_preserves_reentrant_selection_feedback(
    qtbot,
    monkeypatch,
    destination,
    credential_scenario,
    signal_kind,
    selection_action,
) -> None:
    """Preserve valid feedback during reentrant selection changes."""
    repository = InMemoryAccountRepository()

    configs = {
        PublishingDestination.WORDPRESS: {
            "wordpress_config": WordPressConnectionConfig(
                site_url="https://example.com",
                username="admin",
            ),
        },
        PublishingDestination.FACEBOOK: {
            "facebook_config": FacebookPageConfig(
                page_id="1001",
                page_name="Facebook Page",
            ),
        },
        PublishingDestination.INSTAGRAM: {
            "instagram_config": InstagramAccountConfig(
                instagram_user_id="2001",
                username="instagram_account",
            ),
        },
    }

    key_factories = {
        PublishingDestination.WORDPRESS:
            WordPressCredentialKeys.application_password,
        PublishingDestination.FACEBOOK:
            FacebookCredentialKeys.page_access_token,
        PublishingDestination.INSTAGRAM:
            InstagramCredentialKeys.identity_bound_access_token,
    }

    account = Account(
        name="Verification account",
        destination=destination,
        **configs[destination],
    )

    repository.add(account)

    other_account = Account(
        name="Unrelated account",
        destination=destination,
        **configs[destination],
    )

    repository.add(other_account)

    key = key_factories[destination](account)
    other_key = key_factories[destination](other_account)

    assert key != other_key

    backend = InMemoryCredentialStore()
    store = RevisionTrackingCredentialStore(backend)

    store.save(key, "original-secret")

    revision_provider = Mock(
        side_effect=store.stable_revision,
    )

    page = AccountsPage(
        add_account=AddAccount(repository),
        list_accounts=ListAccounts(repository),
        remove_account=RemoveAccount(repository),
        update_account=UpdateAccount(repository),
        wordpress_connection_verifier=Mock(
            spec=ConnectionVerifier,
        ),
        facebook_connection_verifier=Mock(
            spec=FacebookConnectionVerifier,
        ),
        instagram_connection_verifier=Mock(
            spec=InstagramConnectionVerifier,
        ),
        credential_revision_provider=revision_provider,
    )

    qtbot.addWidget(page)

    assert page.account_list.count() == 2

    account_rows = {}

    for row in range(page.account_list.count()):
        page.account_list.setCurrentRow(row)

        selected_account = page.account_list.selected_account()

        assert selected_account is not None

        account_rows[selected_account.id] = row

    assert set(account_rows) == {
        account.id,
        other_account.id,
    }

    original_row = account_rows[account.id]
    other_row = account_rows[other_account.id]

    page.account_list.setCurrentRow(original_row)

    assert page.account_list.selected_account() == account

    controllers = {
        PublishingDestination.WORDPRESS:
            page._verification_controller,
        PublishingDestination.FACEBOOK:
            page._facebook_verification_controller,
        PublishingDestination.INSTAGRAM:
            page._instagram_verification_controller,
    }

    controller = controllers[destination]
    assert controller is not None

    controller.start = Mock()

    page._handle_verify_connection()

    controller.start.assert_called_once_with(account)

    assert page._active_verification_account_id == account.id
    assert page._active_verification_destination == destination

    received: list[Notification] = []
    page.notification_requested.connect(received.append)

    completed = Mock()
    page.verification_finished.connect(completed)

    if credential_scenario == "replaced":
        store.save(key, "replacement-secret")

    elif credential_scenario == "deleted":
        store.delete(key)

    elif credential_scenario == "restored":
        store.save(key, "replacement-secret")
        store.save(key, "original-secret")

        assert store.get(key) == "original-secret"

    elif credential_scenario == "unrelated":
        store.save(other_key, "unrelated-secret")

    elif credential_scenario == "failed_mutation":
        backend.fail_save = True

        with pytest.raises(
            OSError,
            match="Credential mutation failed",
        ):
            store.save(key, "replacement-secret")

    elif credential_scenario == "revision_unavailable":
        revision_provider.side_effect = None
        revision_provider.return_value = None

    elif credential_scenario == "revision_error":
        revision_provider.side_effect = OSError(
            "Sensitive revision lookup failure.",
        )

    # Account identities and configurations remain unchanged.
    assert repository.all() == (account, other_account)

    page.account_status.show_info("Existing account status.")

    previous_text = page.account_status.text()
    previous_status = page.account_status.property("status")

    secret = "sensitive-verification-result-details"

    presentation_method = (
        "show_connection_error"
        if signal_kind == "worker_error"
        else "show_connection_result"
    )

    original_presentation = getattr(
        page.account_status,
        presentation_method,
    )

    presentation_calls = []

    def present_and_change_selection(feedback):
        presentation_calls.append(True)

        original_presentation(feedback)

        if selection_action == "clear_with_ordinary_feedback":
            page.account_list.clearSelection()

            assert not page.account_list.selectedItems()

        else:
            page.account_list.setCurrentRow(other_row)

            assert (
                page.account_list.selected_account()
                == other_account
            )

            assert page.account_list.currentItem() in (
                page.account_list.selectedItems()
            )

            if selection_action in (
                "switch_and_reselect",
                "reselect_with_ordinary_feedback",
            ):
                page.account_list.setCurrentRow(original_row)

                assert (
                    page.account_list.selected_account()
                    == account
                )

                assert page.account_list.currentItem() in (
                    page.account_list.selectedItems()
                )

        if selection_action.endswith("_ordinary_feedback"):
            page.account_status.show_updated()

            assert page.account_status.verification_context is None

    monkeypatch.setattr(
        page.account_status,
        presentation_method,
        present_and_change_selection,
    )

    if signal_kind == "worker_error":
        controller.error_occurred.emit(secret)

    else:
        status = (
            ConnectionStatus.CONNECTED
            if signal_kind == "success"
            else ConnectionStatus.INVALID_CREDENTIALS
        )

        controller.result_ready.emit(
            ConnectionResult(
                status=status,
                message=secret,
            )
        )

    assert presentation_calls == [True]

    # The outcome was accepted before presentation.
    # Its historical notification must remain available.
    assert len(received) == 1

    expected_severity = (
        NotificationSeverity.SUCCESS
        if signal_kind == "success"
        else NotificationSeverity.ERROR
    )

    assert received[0].severity == expected_severity
    assert secret not in received[0].message
    assert secret not in page.account_status.text()

    # Selection changes must not prematurely complete
    # the original verification request.
    assert page._active_verification_account_id == account.id
    assert page._active_verification_destination == destination

    completed.assert_not_called()

    displayed_context = page.account_status.verification_context

    if selection_action == "switch_and_reselect":
        # The original account is genuinely selected again.
        # Its credential revision remains valid.
        assert displayed_context is not None
        assert displayed_context.credential_key == key
        assert displayed_context.credential_revision == (
            store.stable_revision(key)
        )

        assert page.account_status.text() != previous_text

        assert page.account_status.property("status") == (
            "success" if signal_kind == "success" else "error"
        )

        assert page.account_list.selected_account() == account

        assert page.account_list.currentItem() in (
            page.account_list.selectedItems()
        )

    else:
        # A newer ordinary presentation must not acquire
        # ownership belonging to the verification outcome.
        assert displayed_context is None
        assert page.account_status.text() == "Account updated."
        assert page.account_status.property("status") == "success"

        if selection_action == "clear_with_ordinary_feedback":
            assert not page.account_list.selectedItems()

        elif selection_action == "switch_with_ordinary_feedback":
            assert page.account_list.selected_account() == other_account

        else:
            assert page.account_list.selected_account() == account

    assert secret not in page.account_status.text()

    final_text = page.account_status.text()
    final_status = page.account_status.property("status")

    # Verification completion must preserve whichever
    # presentation legitimately owns the displayed feedback.
    controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None

    completed.assert_called_once_with()

    assert (
        page.account_status.verification_context
        == displayed_context
    )

    assert page.account_status.text() == final_text
    assert page.account_status.property("status") == final_status

    # Duplicate completion must remain harmless.
    controller.finished.emit()

    completed.assert_called_once_with()

    assert len(received) == 1

    assert (
        page.account_status.verification_context
        == displayed_context
    )

    assert page.account_status.text() == final_text
    assert page.account_status.property("status") == final_status
