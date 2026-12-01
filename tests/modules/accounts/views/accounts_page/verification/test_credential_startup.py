from threading import Event, Thread
from unittest.mock import Mock

import pytest

from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.account import Account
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
    "scenario",
    [
        "zero_revision",
        "stable_revision",
        "active_save",
        "active_delete",
        "unavailable_revision",
        "provider_exception",
        "negative_revision",
        "boolean_revision",
        "string_revision",
        "float_revision",
    ],
)
def test_verification_requires_stable_credential_revision(
    qtbot,
    monkeypatch,
    destination,
    scenario,
) -> None:
    """Verification must start only with a stable credential revision."""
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

    key = key_factories[destination](account)
    backend = InMemoryCredentialStore()
    store = RevisionTrackingCredentialStore(backend)

    if scenario != "zero_revision":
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

    coordinator = page._verification

    received = []
    page.notification_requested.connect(received.append)

    completed = Mock()
    page.verification_finished.connect(completed)

    entered = Event()
    release = Event()
    errors = []
    worker = None

    sensitive_details = "sensitive-revision-provider-details"

    initial_button_state = page.verify_button.isEnabled()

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

    try:
        if scenario == "active_save":
            original_save = backend.save

            def blocked_save(key, secret):
                block_mutation(original_save, key, secret)

            monkeypatch.setattr(backend, "save", blocked_save)

            worker = Thread(
                target=run_mutation,
                args=(store.save, key, "replacement-secret"),
                daemon=True,
            )

        elif scenario == "active_delete":
            original_delete = backend.delete

            def blocked_delete(key):
                block_mutation(original_delete, key)

            monkeypatch.setattr(backend, "delete", blocked_delete)

            worker = Thread(
                target=run_mutation,
                args=(store.delete, key),
                daemon=True,
            )

        elif scenario == "provider_exception":
            revision_provider.side_effect = OSError(
                sensitive_details,
            )

        elif scenario not in {
            "zero_revision",
            "stable_revision",
        }:
            invalid_revisions = {
                "unavailable_revision": None,
                "negative_revision": -1,
                "boolean_revision": True,
                "string_revision": "1",
                "float_revision": 1.0,
            }

            revision_provider.side_effect = None
            revision_provider.return_value = (
                invalid_revisions[scenario]
            )

        if worker is not None:
            worker.start()

            assert entered.wait(timeout=5)
            assert store.stable_revision(key) is None

        should_start = scenario in {
            "zero_revision",
            "stable_revision",
        }

        page._handle_verify_connection()

        revision_provider.assert_called_once_with(key)

        if should_start:
            controller.start.assert_called_once_with(account)

            assert coordinator._active_credential_key == key

            expected_revision = (
                0 if scenario == "zero_revision" else 1
            )

            assert (
                coordinator._active_credential_revision
                == expected_revision
            )

            assert (
                page._active_verification_account_id
                == account.id
            )

            assert not page.verify_button.isEnabled()

        else:
            controller.start.assert_not_called()

            assert page._active_verification_account_id is None
            assert page._active_verification_destination is None

            assert coordinator._active_credential_key is None
            assert coordinator._active_credential_revision is None

            assert (
                page.verify_button.isEnabled()
                == initial_button_state
            )

            assert (
                sensitive_details
                not in page.account_status.text()
            )

            assert received == []
            completed.assert_not_called()

    finally:
        release.set()

        if worker is not None:
            worker.join(timeout=5)

            assert not worker.is_alive()

    assert errors == []

    if not should_start:
        revision_provider.side_effect = store.stable_revision
        revision_provider.reset_mock()

        stable_revision = store.stable_revision(key)

        assert stable_revision is not None

        page._handle_verify_connection()

        revision_provider.assert_called_once_with(key)
        controller.start.assert_called_once_with(account)

        assert coordinator._active_credential_key == key

        assert (
            coordinator._active_credential_revision
            == stable_revision
        )

        assert (
            page._active_verification_account_id
            == account.id
        )

    controller.finished.emit()

    assert page._active_verification_account_id is None
    assert page._active_verification_destination is None
    assert coordinator._active_credential_key is None
    assert coordinator._active_credential_revision is None

    completed.assert_called_once_with()
