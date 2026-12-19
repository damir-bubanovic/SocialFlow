"""Independent tests for the account removal workflow."""

from unittest.mock import Mock, call

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.errors import (
    AccountStorageError,
)
from socialflow.modules.accounts.services.credential_errors import (
    CredentialStorageError,
)
from socialflow.modules.accounts.services.errors import (
    AccountCredentialCleanupIncompleteError,
    AccountNotFoundError,
)
from socialflow.modules.accounts.views.accounts_page.account_removal import (
    AccountRemovalCoordinator,
)


@pytest.fixture
def workflow():
    deps = Mock()
    account = Mock()
    account.destination = PublishingDestination.WORDPRESS

    deps.account_list.selected_account.return_value = account

    deps.resolve_remove.return_value = deps.remove
    deps.resolve_cleanup.return_value = None
    deps.resolve_wordpress.return_value = deps.delete_wordpress
    deps.resolve_facebook.return_value = deps.delete_facebook
    deps.resolve_instagram.return_value = deps.delete_instagram

    coordinator = AccountRemovalCoordinator(
        account_list=deps.account_list,
        account_status=deps.account_status,
        refresh_accounts=deps.refresh,
        accounts_changed=deps.changed,
        notify_outcome=deps.notify,
        remove_account=deps.resolve_remove,
        remove_account_with_credential_cleanup=deps.resolve_cleanup,
        delete_wordpress_credentials=deps.resolve_wordpress,
        delete_facebook_credentials=deps.resolve_facebook,
        delete_instagram_credentials=deps.resolve_instagram,
    )

    return coordinator, deps, account


def assert_success(deps):
    assert deps.mock_calls[-4:] == [
        call.refresh(),
        call.account_status.show_removed(),
        call.changed(),
        call.notify(
            NotificationSeverity.SUCCESS,
            "Account removed",
            "The account was removed successfully.",
        ),
    ]


def assert_cleanup_warning(deps):
    assert deps.mock_calls[-4:] == [
        call.refresh(),
        call.account_status.show_remove_error(),
        call.changed(),
        call.notify(
            NotificationSeverity.WARNING,
            "Account removed with cleanup warning",
            "The account was removed, but credential cleanup is incomplete.",
        ),
    ]


def assert_removal_failure(deps):
    assert deps.mock_calls[-2:] == [
        call.account_status.show_remove_error(),
        call.notify(
            NotificationSeverity.ERROR,
            "Account removal failed",
            "The account removal did not complete successfully.",
        ),
    ]

    deps.refresh.assert_not_called()
    deps.changed.assert_not_called()


def assert_no_legacy_cleanup(deps):
    deps.resolve_wordpress.assert_not_called()
    deps.resolve_facebook.assert_not_called()
    deps.resolve_instagram.assert_not_called()

    deps.delete_wordpress.execute.assert_not_called()
    deps.delete_facebook.execute.assert_not_called()
    deps.delete_instagram.execute.assert_not_called()
    deps.delete_instagram.delete_account_credentials.assert_not_called()


def test_missing_selection_has_no_side_effects(workflow):
    coordinator, deps, _ = workflow
    deps.account_list.selected_account.return_value = None

    coordinator.remove()

    assert deps.mock_calls == [
        call.account_list.selected_account(),
    ]


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_crash_safe_removal_avoids_duplicate_cleanup(
    workflow,
    destination,
):
    coordinator, deps, account = workflow

    account.destination = destination
    deps.resolve_cleanup.return_value = deps.cleanup

    coordinator.remove()

    deps.cleanup.execute.assert_called_once_with(account)
    deps.resolve_remove.assert_not_called()
    deps.remove.execute.assert_not_called()

    assert_no_legacy_cleanup(deps)
    assert_success(deps)


def test_incomplete_crash_safe_cleanup_reports_warning(workflow):
    coordinator, deps, account = workflow

    deps.resolve_cleanup.return_value = deps.cleanup
    deps.cleanup.execute.side_effect = (
        AccountCredentialCleanupIncompleteError("cleanup failed")
    )

    coordinator.remove()

    deps.cleanup.execute.assert_called_once_with(account)
    deps.remove.execute.assert_not_called()

    assert_no_legacy_cleanup(deps)
    assert_cleanup_warning(deps)


@pytest.mark.parametrize(
    "error_type",
    [
        AccountNotFoundError,
        AccountStorageError,
        OSError,
    ],
)
@pytest.mark.parametrize("crash_safe", [False, True])
def test_failed_removal_prevents_credential_deletion(
    workflow,
    error_type,
    crash_safe,
):
    coordinator, deps, account = workflow

    if crash_safe:
        deps.resolve_cleanup.return_value = deps.cleanup
        service = deps.cleanup
    else:
        service = deps.remove

    service.execute.side_effect = error_type("removal failed")

    coordinator.remove()

    service.execute.assert_called_once_with(account)

    assert_no_legacy_cleanup(deps)
    assert_removal_failure(deps)


@pytest.mark.parametrize(
    "destination, provider",
    [
        (PublishingDestination.WORDPRESS, "wordpress"),
        (PublishingDestination.FACEBOOK, "facebook"),
        (PublishingDestination.INSTAGRAM, "instagram"),
    ],
)
def test_legacy_removal_cleans_only_matching_credentials(
    workflow,
    destination,
    provider,
):
    coordinator, deps, account = workflow
    account.destination = destination

    coordinator.remove()

    deps.remove.execute.assert_called_once_with(account)

    for name in ("wordpress", "facebook", "instagram"):
        resolver = getattr(deps, f"resolve_{name}")
        service = getattr(deps, f"delete_{name}")

        method_name = (
            "delete_account_credentials"
            if name == "instagram"
            else "execute"
        )

        operation = getattr(service, method_name)

        if name == provider:
            expected_calls = (
                1 if name == "facebook" else 2
            )

            assert resolver.call_count == expected_calls
            operation.assert_called_once_with(account)
        else:
            resolver.assert_not_called()
            operation.assert_not_called()

    method_name = (
        "delete_account_credentials"
        if provider == "instagram"
        else "execute"
    )

    deletion = getattr(
        getattr(call, f"delete_{provider}"),
        method_name,
    )(account)

    deps.delete_instagram.execute.assert_not_called()

    assert deps.mock_calls.index(
        call.remove.execute(account)
    ) < deps.mock_calls.index(deletion)

    if destination == PublishingDestination.FACEBOOK:
        deps.delete_facebook.delete_user_access_token.assert_called_once_with(
            account
        )
    else:
        deps.delete_facebook.delete_user_access_token.assert_not_called()

    assert_success(deps)


@pytest.mark.parametrize(
    "destination, provider",
    [
        (PublishingDestination.WORDPRESS, "wordpress"),
        (PublishingDestination.FACEBOOK, "facebook"),
        (PublishingDestination.INSTAGRAM, "instagram"),
    ],
)
def test_legacy_cleanup_failure_reports_warning(
    workflow,
    destination,
    provider,
):
    coordinator, deps, account = workflow
    account.destination = destination

    service = getattr(deps, f"delete_{provider}")

    method_name = (
        "delete_account_credentials"
        if provider == "instagram"
        else "execute"
    )

    operation = getattr(service, method_name)

    operation.side_effect = CredentialStorageError(
        "credential deletion failed"
    )

    coordinator.remove()

    deps.remove.execute.assert_called_once_with(account)
    operation.assert_called_once_with(account)

    assert_cleanup_warning(deps)


@pytest.mark.parametrize(
    "destination, provider",
    [
        (PublishingDestination.WORDPRESS, "wordpress"),
        (PublishingDestination.FACEBOOK, "facebook"),
        (PublishingDestination.INSTAGRAM, "instagram"),
    ],
)
def test_missing_optional_legacy_cleanup_service(
    workflow,
    destination,
    provider,
):
    coordinator, deps, account = workflow
    account.destination = destination

    getattr(
        deps,
        f"resolve_{provider}",
    ).return_value = None

    coordinator.remove()

    deps.remove.execute.assert_called_once_with(account)

    deps.delete_wordpress.execute.assert_not_called()
    deps.delete_facebook.execute.assert_not_called()
    deps.delete_instagram.execute.assert_not_called()
    deps.delete_instagram.delete_account_credentials.assert_not_called()

    assert_success(deps)


def test_cleanup_service_is_resolved_dynamically(workflow):
    coordinator, deps, account = workflow

    coordinator.remove()

    deps.remove.execute.assert_called_once_with(account)
    deps.delete_wordpress.execute.assert_called_once_with(account)

    deps.reset_mock()
    deps.resolve_cleanup.return_value = deps.cleanup

    coordinator.remove()

    deps.cleanup.execute.assert_called_once_with(account)
    deps.resolve_remove.assert_not_called()
    deps.remove.execute.assert_not_called()

    assert_no_legacy_cleanup(deps)
    assert_success(deps)


def test_legacy_removal_service_is_resolved_dynamically(workflow):
    coordinator, deps, account = workflow

    deps.resolve_remove.return_value = deps.replacement_remove

    coordinator.remove()

    deps.remove.execute.assert_not_called()
    deps.replacement_remove.execute.assert_called_once_with(account)

    assert_success(deps)


def test_legacy_credential_service_is_resolved_dynamically(workflow):
    coordinator, deps, account = workflow

    deps.resolve_wordpress.return_value = (
        deps.replacement_wordpress
    )

    coordinator.remove()

    deps.delete_wordpress.execute.assert_not_called()
    deps.replacement_wordpress.execute.assert_called_once_with(
        account
    )

    assert_success(deps)
