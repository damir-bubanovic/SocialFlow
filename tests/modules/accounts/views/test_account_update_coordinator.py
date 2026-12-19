"""Independent tests for account update orchestration."""

from unittest.mock import Mock, call

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.instagram_account_config import (
    InstagramAccountConfig,
)
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.errors import (
    AccountNotFoundError,
    DuplicateAccountError,
    InvalidAccountError,
)
from socialflow.modules.accounts.views.accounts_page.account_update import (
    AccountUpdateCoordinator,
)


@pytest.fixture
def workflow():
    deps = Mock()

    current = Mock()
    current.destination = PublishingDestination.WORDPRESS

    updated = Mock()
    updated.destination = PublishingDestination.WORDPRESS
    updated.name = "Updated account"
    updated.wordpress_config = None
    updated.facebook_config = None
    updated.instagram_config = None

    deps.account_list.selected_account.return_value = current
    deps.form.account.return_value = updated
    deps.form.wordpress_application_password.return_value = "test-password"
    deps.form.take_instagram_access_token.return_value = "test-token"
    deps.form.facebook_user_access_token.return_value = ""
    deps.form.instagram_user_access_token_for_save.return_value = ""
    deps.form.selected_facebook_page_token.return_value = ""

    deps.resolve_list.return_value = deps.list_accounts
    deps.resolve_update.return_value = deps.update
    deps.resolve_save_wordpress.return_value = deps.save_wordpress
    deps.resolve_save_facebook.return_value = deps.save_facebook
    deps.resolve_delete_wordpress.return_value = deps.delete_wordpress
    deps.resolve_delete_facebook.return_value = deps.delete_facebook
    deps.resolve_delete_instagram.return_value = deps.delete_instagram
    deps.resolve_get_facebook.return_value = deps.get_facebook
    deps.resolve_conversion.return_value = deps.conversion
    deps.resolve_identity.return_value = deps.identity

    deps.list_accounts.execute.return_value = [current]
    deps.get_facebook.execute.return_value = "previous-token"

    coordinator = AccountUpdateCoordinator(
        account_form=deps.form,
        account_list=deps.account_list,
        account_status=deps.status,
        refresh_accounts=deps.refresh,
        accounts_changed=deps.changed,
        notify_outcome=deps.notify,
        list_accounts=deps.resolve_list,
        update_account=deps.resolve_update,
        save_wordpress_credentials=deps.resolve_save_wordpress,
        save_facebook_credentials=deps.resolve_save_facebook,
        delete_wordpress_credentials=deps.resolve_delete_wordpress,
        delete_facebook_credentials=deps.resolve_delete_facebook,
        delete_instagram_credentials=deps.resolve_delete_instagram,
        get_facebook_credentials=deps.resolve_get_facebook,
        update_account_with_credential_cleanup=deps.resolve_conversion,
        update_instagram_account_identity=deps.resolve_identity,
        save_selected_facebook_page_token=deps.save_selected_facebook,
        save_facebook_user_access_token=deps.save_facebook_user,
        save_instagram_access_token=deps.save_instagram,
        save_instagram_user_access_token=deps.save_instagram_user,
    )

    return coordinator, deps, current, updated


def assert_success(deps):
    deps.refresh.assert_called_once_with()
    deps.status.show_updated.assert_called_once_with()
    deps.status.show_error.assert_not_called()
    deps.changed.assert_called_once_with()
    deps.notify.assert_called_once_with(
        NotificationSeverity.SUCCESS,
        "Account updated",
        "The account was updated successfully.",
    )


def assert_warning(deps, title, message):
    deps.refresh.assert_called_once_with()
    deps.status.show_error.assert_called_once_with()
    deps.status.show_updated.assert_not_called()
    deps.changed.assert_called_once_with()
    deps.notify.assert_called_once_with(
        NotificationSeverity.WARNING,
        title,
        message,
    )


def assert_generic_failure(deps):
    deps.status.show_error.assert_called_once_with()
    deps.status.show_updated.assert_not_called()
    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account update failed",
        "The account update did not complete successfully.",
    )


def configure_instagram_identity(current, updated):
    current.destination = PublishingDestination.INSTAGRAM
    updated.destination = PublishingDestination.INSTAGRAM

    current.instagram_config = Mock()
    current.instagram_config.instagram_user_id = "old-user"

    updated.instagram_config = Mock()
    updated.instagram_config.instagram_user_id = "new-user"
    updated.instagram_config.is_complete.return_value = True


def test_missing_selection_has_no_side_effects(workflow):
    coordinator, deps, _, _ = workflow

    deps.account_list.selected_account.return_value = None

    coordinator.update()

    deps.form.account.assert_not_called()
    deps.form.take_instagram_access_token.assert_not_called()
    deps.resolve_update.assert_not_called()
    deps.refresh.assert_not_called()
    deps.changed.assert_not_called()
    deps.notify.assert_not_called()


def test_wordpress_update_preserves_uuid_and_operation_order(workflow):
    coordinator, deps, current, updated = workflow

    coordinator.update()

    deps.update.execute.assert_called_once_with(current, updated)
    deps.save_wordpress.execute.assert_called_once()

    account, password = deps.save_wordpress.execute.call_args.args

    assert account.id == current.id
    assert account.name == updated.name
    assert account.destination == PublishingDestination.WORDPRESS
    assert password == "test-password"

    deps.form.take_instagram_access_token.assert_called_once_with()

    assert_success(deps)

    expected_order = [
        call.update.execute(current, updated),
        call.save_wordpress.execute(account, "test-password"),
        call.refresh(),
        call.status.show_updated(),
        call.changed(),
        call.notify(
            NotificationSeverity.SUCCESS,
            "Account updated",
            "The account was updated successfully.",
        ),
    ]

    positions = [
        deps.mock_calls.index(item)
        for item in expected_order
    ]

    assert positions == sorted(positions)


def test_wordpress_update_allows_optional_save_service(workflow):
    coordinator, deps, current, updated = workflow

    deps.resolve_save_wordpress.return_value = None

    coordinator.update()

    deps.update.execute.assert_called_once_with(current, updated)
    deps.save_wordpress.execute.assert_not_called()

    assert_success(deps)


@pytest.mark.parametrize(
    "failure",
    [
        AccountNotFoundError,
        DuplicateAccountError,
        InvalidAccountError,
        AccountStorageError,
        OSError,
    ],
)
def test_metadata_failure_stops_post_update_operations(
    workflow,
    failure,
):
    coordinator, deps, _, _ = workflow

    deps.update.execute.side_effect = failure("update failure")

    coordinator.update()

    deps.save_wordpress.execute.assert_not_called()
    deps.save_instagram.assert_not_called()
    deps.delete_wordpress.execute.assert_not_called()
    deps.delete_facebook.execute.assert_not_called()
    deps.delete_instagram.execute.assert_not_called()
    deps.delete_instagram.delete_account_credentials.assert_not_called()
    deps.refresh.assert_not_called()
    deps.changed.assert_not_called()

    assert_generic_failure(deps)


def test_wordpress_credential_failure_reports_partial_success(workflow):
    coordinator, deps, current, updated = workflow

    deps.save_wordpress.execute.side_effect = (
        CredentialStorageError("save failure")
    )

    coordinator.update()

    deps.update.execute.assert_called_once_with(current, updated)

    assert_warning(
        deps,
        "Account updated with credential warning",
        "The account was updated, but credentials could not be saved.",
    )


def test_invalid_instagram_identity_stops_update(workflow):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)
    updated.instagram_config.is_complete.return_value = False

    coordinator.update()

    deps.identity.execute.assert_not_called()
    deps.update.execute.assert_not_called()
    deps.save_instagram.assert_not_called()

    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account update failed",
        "A valid Instagram user ID is required.",
    )


def test_instagram_identity_change_requires_replacement_token(workflow):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)
    deps.form.take_instagram_access_token.return_value = "   "

    coordinator.update()

    deps.identity.execute.assert_not_called()
    deps.update.execute.assert_not_called()
    deps.save_instagram.assert_not_called()

    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account update failed",
        "Changing the Instagram user ID requires a replacement access token.",
    )


def test_instagram_identity_change_uses_dedicated_service(workflow):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    coordinator.update()

    deps.identity.execute.assert_called_once_with(
        current,
        updated,
        "test-token",
    )

    deps.update.execute.assert_not_called()
    deps.save_instagram.assert_not_called()
    deps.form.take_instagram_access_token.assert_called_once_with()

    assert_success(deps)


def test_instagram_identity_replacement_requires_service(workflow):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)
    deps.resolve_identity.return_value = None

    coordinator.update()

    deps.identity.execute.assert_not_called()
    deps.update.execute.assert_not_called()

    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account update failed",
        "Instagram identity replacement is unavailable.",
    )


@pytest.mark.parametrize(
    "failure",
    [CredentialStorageError, AccountStorageError, OSError],
)
def test_instagram_identity_replacement_failure(workflow, failure):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    deps.identity.execute.side_effect = failure("identity failure")

    coordinator.update()

    deps.update.execute.assert_not_called()
    deps.save_instagram.assert_not_called()
    deps.refresh.assert_called_once_with()
    deps.changed.assert_called_once_with()
    deps.status.show_error.assert_called_once_with()
    deps.status.show_updated.assert_not_called()

    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account update failed",
        "The Instagram identity replacement did not complete successfully.",
    )


def test_unchanged_instagram_identity_uses_regular_update(workflow):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    updated.instagram_config.instagram_user_id = (
        current.instagram_config.instagram_user_id
    )

    coordinator.update()

    deps.identity.execute.assert_not_called()
    deps.update.execute.assert_called_once_with(current, updated)
    deps.save_instagram.assert_called_once()

    account, token = deps.save_instagram.call_args.args

    assert account.id == current.id
    assert account.destination == PublishingDestination.INSTAGRAM
    assert token == "test-token"

    assert_success(deps)


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_provider_conversion_uses_crash_safe_service(
    workflow,
    destination,
):
    coordinator, deps, current, updated = workflow

    current.destination = destination

    coordinator.update()

    deps.conversion.execute.assert_called_once_with(
        current,
        updated,
    )

    deps.update.execute.assert_not_called()
    deps.delete_instagram.execute.assert_not_called()
    deps.delete_instagram.delete_account_credentials.assert_not_called()
    deps.delete_facebook.execute.assert_not_called()

    deps.delete_facebook.delete_user_access_token.assert_not_called()

    assert_success(deps)


def test_instagram_conversion_preserves_legacy_cleanup(workflow):
    coordinator, deps, current, updated = workflow

    current.destination = PublishingDestination.INSTAGRAM
    deps.resolve_conversion.return_value = None

    coordinator.update()

    deps.conversion.execute.assert_not_called()
    deps.update.execute.assert_called_once_with(current, updated)
    deps.delete_instagram.delete_account_credentials.assert_called_once_with(
        current
    )
    deps.delete_instagram.execute.assert_not_called()

    assert_success(deps)


def test_legacy_instagram_conversion_reports_missing_cleanup_service(
    workflow,
):
    coordinator, deps, current, updated = workflow

    current.destination = PublishingDestination.INSTAGRAM
    deps.resolve_conversion.return_value = None
    deps.resolve_delete_instagram.return_value = None

    coordinator.update()

    deps.update.execute.assert_called_once_with(current, updated)
    deps.delete_instagram.execute.assert_not_called()
    deps.delete_instagram.delete_account_credentials.assert_not_called()

    assert_warning(
        deps,
        "Account updated with cleanup warning",
        "The account was updated, but credential cleanup is incomplete.",
    )


@pytest.mark.parametrize(
    "destination, service_name",
    [
        (PublishingDestination.WORDPRESS, "delete_wordpress"),
        (PublishingDestination.FACEBOOK, "delete_facebook"),
        (PublishingDestination.INSTAGRAM, "delete_instagram"),
    ],
)
def test_provider_conversion_reports_cleanup_failure(
    workflow,
    destination,
    service_name,
):
    coordinator, deps, current, updated = workflow

    current.destination = destination

    updated.destination = (
        PublishingDestination.INSTAGRAM
        if destination != PublishingDestination.INSTAGRAM
        else PublishingDestination.WORDPRESS
    )

    if updated.destination == PublishingDestination.INSTAGRAM:
        updated.instagram_config = InstagramAccountConfig(
            instagram_user_id="12345",
            username="test_instagram",
        )

    deps.resolve_conversion.return_value = None

    service = getattr(deps, service_name)

    method_name = (
        "delete_account_credentials"
        if destination == PublishingDestination.INSTAGRAM
        else "execute"
    )

    operation = getattr(service, method_name)
    operation.side_effect = CredentialStorageError("cleanup failure")

    coordinator.update()

    deps.update.execute.assert_called_once_with(current, updated)
    operation.assert_called_once_with(current)

    assert_warning(
        deps,
        "Account updated with cleanup warning",
        "The account was updated, but credential cleanup is incomplete.",
    )


def test_facebook_preparation_failure_prevents_metadata_update(workflow):
    coordinator, deps, current, updated = workflow

    current.destination = PublishingDestination.FACEBOOK
    updated.destination = PublishingDestination.FACEBOOK

    current.facebook_config = Mock()
    current.facebook_config.page_id = "old-page"

    updated.facebook_config = Mock()
    updated.facebook_config.page_id = "new-page"

    deps.get_facebook.execute.side_effect = (
        CredentialStorageError("read failure")
    )

    coordinator.update()

    deps.update.execute.assert_not_called()
    deps.delete_facebook.execute.assert_not_called()
    deps.save_selected_facebook.assert_not_called()

    assert_generic_failure(deps)


def test_facebook_metadata_failure_restores_deleted_token(workflow):
    coordinator, deps, current, updated = workflow

    current.destination = PublishingDestination.FACEBOOK
    updated.destination = PublishingDestination.FACEBOOK

    current.facebook_config = Mock()
    current.facebook_config.page_id = "old-page"

    updated.facebook_config = Mock()
    updated.facebook_config.page_id = "new-page"

    deps.update.execute.side_effect = AccountStorageError("update failure")

    coordinator.update()

    deps.delete_facebook.execute.assert_called_once_with(current)

    deps.save_facebook.execute.assert_called_once_with(
        current,
        "previous-token",
    )

    expected_order = [
        call.delete_facebook.execute(current),
        call.update.execute(current, updated),
        call.save_facebook.execute(current, "previous-token"),
    ]

    positions = [
        deps.mock_calls.index(item)
        for item in expected_order
    ]

    assert positions == sorted(positions)

    assert_generic_failure(deps)


def test_update_resolves_services_at_operation_time(workflow):
    coordinator, deps, current, updated = workflow

    replacement = Mock()
    deps.resolve_update.return_value = replacement

    coordinator.update()

    deps.update.execute.assert_not_called()
    replacement.execute.assert_called_once_with(current, updated)

    assert_success(deps)

@pytest.mark.parametrize("identity_changes", [False, True])
def test_instagram_update_saves_discovery_token(
    workflow,
    identity_changes,
):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    if not identity_changes:
        updated.instagram_config.instagram_user_id = (
            current.instagram_config.instagram_user_id
        )

    deps.form.instagram_user_access_token_for_save.return_value = (
        "discovery-token"
    )

    coordinator.update()

    deps.save_instagram_user.assert_called_once()

    account, token = deps.save_instagram_user.call_args.args

    assert account.id == current.id
    assert account.destination == PublishingDestination.INSTAGRAM
    assert token == "discovery-token"

    assert_success(deps)


@pytest.mark.parametrize("identity_changes", [False, True])
def test_instagram_discovery_save_failure_reports_warning(
    workflow,
    identity_changes,
):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    if not identity_changes:
        updated.instagram_config.instagram_user_id = (
            current.instagram_config.instagram_user_id
        )

    deps.form.instagram_user_access_token_for_save.return_value = (
        "discovery-token"
    )

    deps.save_instagram_user.side_effect = CredentialStorageError(
        "Sensitive storage failure"
    )

    coordinator.update()

    assert_warning(
        deps,
        "Account updated with credential warning",
        "The account was updated, but the Instagram User "
        "access token could not be saved.",
    )


def test_failed_instagram_identity_update_does_not_save_discovery_token(
    workflow,
):
    coordinator, deps, current, updated = workflow

    configure_instagram_identity(current, updated)

    deps.form.instagram_user_access_token_for_save.return_value = (
        "discovery-token"
    )

    deps.identity.execute.side_effect = CredentialStorageError(
        "Identity replacement failed"
    )

    coordinator.update()

    deps.save_instagram_user.assert_not_called()