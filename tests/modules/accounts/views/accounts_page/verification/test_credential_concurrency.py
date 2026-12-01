from threading import Event, Thread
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
def test_verification_outcomes_during_active_credential_mutation(
    qtbot,
    monkeypatch,
    destination,
    mutation_scope,
    mutation_kind,
    signal_kind,
) -> None:
    """Active mutations must invalidate only affected verification outcomes."""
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

    entered = Event()
    release = Event()
    errors = []

    def block_mutation(operation, *args):
        entered.set()

        if not release.wait(timeout=5):
            raise RuntimeError("Mutation release timed out.")

        operation(*args)

    def run_mutation(operation, *args):
        try:
            operation(*args)
        except BaseException as error:
            errors.append(error)

    if mutation_kind == "save":
        original_save = backend.save

        def blocked_save(key, secret):
            block_mutation(original_save, key, secret)

        monkeypatch.setattr(backend, "save", blocked_save)

        worker = Thread(
            target=run_mutation,
            args=(store.save, mutation_key, "replacement-secret"),
            daemon=True,
        )

    else:
        original_delete = backend.delete

        def blocked_delete(key):
            block_mutation(original_delete, key)

        monkeypatch.setattr(backend, "delete", blocked_delete)

        worker = Thread(
            target=run_mutation,
            args=(store.delete, mutation_key),
            daemon=True,
        )

    worker.start()

    try:
        assert entered.wait(timeout=5)
        assert worker.is_alive()
        assert store.stable_revision(mutation_key) is None

        if mutation_scope == "same_key":
            assert store.stable_revision(key) is None
        else:
            assert store.stable_revision(key) == original_revision

        assert repository.all() == (account,)

        page.account_status.show_info("Existing account status.")

        previous_text = page.account_status.text()
        previous_status = page.account_status.property("status")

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

        expected_notification = mutation_scope == "unrelated_key"

        if expected_notification:
            assert len(received) == 1

            expected_severity = (
                NotificationSeverity.SUCCESS
                if signal_kind == "success"
                else NotificationSeverity.ERROR
            )

            expected_status = (
                "success"
                if signal_kind == "success"
                else "error"
            )

            assert received[0].severity == expected_severity
            assert secret not in received[0].message
            assert secret not in page.account_status.text()
            assert page.account_status.text() != previous_text
            assert (
                page.account_status.property("status")
                == expected_status
            )

        else:
            assert received == []
            assert page.account_status.text() == previous_text
            assert (
                page.account_status.property("status")
                == previous_status
            )

        assert page._active_verification_account_id == account.id
        assert page._active_verification_destination == destination

        completed.assert_not_called()

        controller.finished.emit()

        assert page._active_verification_account_id is None
        assert page._active_verification_destination is None

        completed.assert_called_once_with()

        controller.finished.emit()

        completed.assert_called_once_with()

    finally:
        release.set()
        worker.join(timeout=5)

        assert not worker.is_alive()

    assert errors == []
    assert store.stable_revision(mutation_key) is not None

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

    assert page._verification._active_credential_key is None
    assert page._verification._active_credential_revision is None
