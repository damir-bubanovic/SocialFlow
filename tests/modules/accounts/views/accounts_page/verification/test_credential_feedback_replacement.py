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
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
@pytest.mark.parametrize(
    "mutation_scope",
    ["same_key", "unrelated_key"],
)
@pytest.mark.parametrize(
    "mutation_kind",
    ["save", "delete"],
)
@pytest.mark.parametrize(
    "signal_kind",
    ["success", "failure", "worker_error"],
)
def test_verification_preserves_reentrant_operation_feedback(
    qtbot,
    monkeypatch,
    destination,
    mutation_scope,
    mutation_kind,
    signal_kind,
) -> None:
    """Protect inline status during reentrant widget updates."""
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

    mutation_key = (
        key if mutation_scope == "same_key" else other_key
    )

    original_revision = store.stable_revision(key)

    assert original_revision is not None

    widget_method = (
        "show_connection_error"
        if signal_kind == "worker_error"
        else "show_connection_result"
    )

    original_presentation = getattr(
        page.account_status,
        widget_method,
    )

    store.save(other_key, "unrelated-original-secret")

    mutation_performed = False

    def present_then_mutate(*args, **kwargs):
        nonlocal mutation_performed

        result = original_presentation(*args, **kwargs)

        if not mutation_performed:
            mutation_performed = True

            if mutation_kind == "save":
                store.save(
                    mutation_key,
                    "replacement-secret",
                )
            else:
                store.delete(mutation_key)

            page.account_status.show_updated()

        return result

    monkeypatch.setattr(
        page.account_status,
        widget_method,
        present_then_mutate,
    )

    assert repository.all() == (account,)

    page.account_status.show_info("Existing account status.")

    previous_text = page.account_status.text()

    secret = "sensitive-verification-result-details"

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

    assert mutation_performed

    if mutation_scope == "same_key":
        assert (
            store.stable_revision(key)
            == original_revision + 1
        )
    else:
        assert (
            store.stable_revision(key)
            == original_revision
        )

    assert len(received) == 1

    notification = received[0]

    assert notification.source == "accounts"
    assert secret not in notification.message
    assert secret not in notification.title
    assert notification.technical_details is None

    expected_severity = (
        NotificationSeverity.SUCCESS
        if signal_kind == "success"
        else NotificationSeverity.ERROR
    )

    assert notification.severity == expected_severity

    # Newer operation feedback must remain untouched,
    # regardless of which credential was mutated.
    assert page.account_status.text() != previous_text
    assert page.account_status.text() == "Account updated."
    assert page.account_status.property("status") == "success"
    assert page.account_status.verification_context is None
    assert secret not in page.account_status.text()

    assert page._active_verification_account_id == account.id
    assert page._active_verification_destination == destination

    completed.assert_not_called()

    controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None

    completed.assert_called_once_with()

    controller.finished.emit()

    completed.assert_called_once_with()


    assert page.account_status.text() == "Account updated."
    assert page.account_status.property("status") == "success"
    assert page.account_status.verification_context is None
