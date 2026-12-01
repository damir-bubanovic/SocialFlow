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
from socialflow.ui.credential_revision_bridge import (
    CredentialRevisionBridge,
)


@pytest.mark.parametrize(
    "destination, signal_kind, mutation",
    [
        (PublishingDestination.WORDPRESS, "success", "replace"),
        (PublishingDestination.FACEBOOK, "success", "replace"),
        (PublishingDestination.INSTAGRAM, "success", "replace"),
        (PublishingDestination.WORDPRESS, "failure", "delete"),
        (PublishingDestination.FACEBOOK, "worker_error", "replace"),
        (PublishingDestination.INSTAGRAM, "success", "unrelated"),
    ],
)
def test_completed_verification_feedback_tracks_credential_changes(
    qtbot,
    destination,
    signal_kind,
    mutation,
) -> None:
    """Completed verification feedback must remain revision-bound."""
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

    key = key_factories[destination](account)
    other_key = key_factories[destination](other_account)

    assert key != other_key

    backend = InMemoryCredentialStore()
    store = RevisionTrackingCredentialStore(backend)

    store.save(key, "original-secret")

    bridge = CredentialRevisionBridge(store)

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
        credential_revision_provider=store.stable_revision,
        credential_revision_bridge=bridge,
    )

    qtbot.addWidget(page)
    page.account_list.setCurrentRow(0)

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

    secret = "sensitive-verification-result-details"

    try:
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

        assert len(received) == 1

        historical_notification = received[0]

        expected_severity = (
            NotificationSeverity.SUCCESS
            if signal_kind == "success"
            else NotificationSeverity.ERROR
        )

        assert historical_notification.severity == expected_severity

        if signal_kind == "success":
            provider_name = {
                PublishingDestination.WORDPRESS: "WordPress",
                PublishingDestination.FACEBOOK: "Facebook",
                PublishingDestination.INSTAGRAM: "Instagram",
            }[destination]

            assert historical_notification.message == (
                f"The {provider_name} account connection "
                "was successfully verified."
            )
        assert secret not in historical_notification.message
        assert secret not in page.account_status.text()

        controller.finished.emit()

        completed.assert_called_once_with()

        assert page._active_verification_account_id is None
        assert page._active_verification_destination is None
        assert page._verification._active_credential_key is None
        assert page._verification._active_credential_revision is None

        displayed_context = page.account_status.verification_context

        assert displayed_context is not None
        assert displayed_context.credential_key == key
        assert displayed_context.credential_revision == 1

        previous_text = page.account_status.text()
        previous_status = page.account_status.property("status")

        assert previous_text
        assert previous_status == (
            "success" if signal_kind == "success" else "error"
        )

        events = []
        bridge.revision_changed.connect(
            lambda key, revision: events.append((key, revision))
        )

        mutation_key = other_key if mutation == "unrelated" else key

        if mutation == "delete":
            store.delete(key)
        else:
            store.save(mutation_key, "replacement-secret")

        # Credential events must be delivered asynchronously.
        assert events == []

        qtbot.waitUntil(
            lambda: len(events) == 1,
            timeout=5000,
        )

        expected_revision = (
            1 if mutation == "unrelated" else 2
        )

        assert events == [(mutation_key, expected_revision)]

        if mutation == "unrelated":
            assert (
                page.account_status.verification_context
                == displayed_context
            )
            assert page.account_status.text() == previous_text
            assert (
                page.account_status.property("status")
                == previous_status
            )
        else:
            assert page.account_status.verification_context is None
            assert page.account_status.text() == ""
            assert page.account_status.property("status") == ""

        # The original notification remains a historical outcome.
        assert received == [historical_notification]
        assert received[0] is historical_notification

        completed.assert_called_once_with()

        assert page._active_verification_account_id is None
        assert repository.all() == (account,)

    finally:
        page.shutdown()
        bridge.close()
