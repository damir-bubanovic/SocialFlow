"""Independent tests for account creation coordination."""

from unittest.mock import Mock, call

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.services.errors import (
    AccountNotFoundError,
    DuplicateAccountError,
    InvalidAccountError,
)
from socialflow.modules.accounts.views.accounts_page.account_creation import (
    AccountCreationCoordinator,
)


@pytest.fixture
def workflow():
    deps = Mock()

    account = Mock()
    account.destination = PublishingDestination.WORDPRESS

    deps.form.selected_destination.return_value = account.destination
    deps.form.account.return_value = account
    deps.form.wordpress_application_password.return_value = "test-password"
    deps.form.take_instagram_access_token.return_value = "test-token"
    deps.form.facebook_user_access_token.return_value = "test-user-token"
    deps.form.instagram_user_access_token_for_save.return_value = ""

    coordinator = AccountCreationCoordinator(
        account_form=deps.form,
        account_status=deps.status,
        refresh_accounts=deps.refresh,
        accounts_changed=deps.changed,
        notify_outcome=deps.notify,
        add_account=deps.resolve_add,
        remove_account=deps.resolve_remove,
        save_wordpress_credentials=deps.resolve_wordpress,
        save_selected_facebook_page_token=deps.save_facebook,
        save_facebook_user_access_token=deps.save_facebook_user,
        save_instagram_access_token=deps.save_instagram,
        save_instagram_user_access_token=deps.save_instagram_user,
    )

    return coordinator, deps, account


def test_missing_destination_prevents_creation(workflow):
    coordinator, deps, _ = workflow

    deps.form.selected_destination.return_value = None

    coordinator.create()

    deps.form.account.assert_not_called()
    deps.resolve_add.assert_not_called()
    deps.status.show_error.assert_called_once_with()
    deps.refresh.assert_not_called()
    deps.changed.assert_not_called()

    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account creation failed",
        "The account creation did not complete successfully.",
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.FACEBOOK,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_successful_creation(workflow, destination):
    coordinator, deps, account = workflow

    account.destination = destination
    deps.form.selected_destination.return_value = destination

    coordinator.create()

    deps.resolve_add.return_value.execute.assert_called_once_with(
        account
    )

    deps.form.take_instagram_access_token.assert_called_once_with()

    if destination == PublishingDestination.WORDPRESS:
        deps.resolve_wordpress.return_value.execute.assert_called_once_with(
            account,
            "test-password",
        )
    else:
        deps.resolve_wordpress.assert_not_called()

    if destination == PublishingDestination.FACEBOOK:
        deps.save_facebook.assert_called_once_with(account)

        deps.save_facebook_user.assert_called_once_with(
            account,
            "test-user-token",
        )
    else:
        deps.save_facebook.assert_not_called()
        deps.save_facebook_user.assert_not_called()

    if destination == PublishingDestination.INSTAGRAM:
        deps.save_instagram.assert_called_once_with(
            account,
            "test-token",
        )
    else:
        deps.save_instagram.assert_not_called()

    assert deps.mock_calls[-4:] == [
        call.refresh(),
        call.status.show_success(),
        call.changed(),
        call.notify(
            NotificationSeverity.SUCCESS,
            "Account added",
            "The account was added successfully.",
        ),
    ]


@pytest.mark.parametrize(
    "error",
    [
        DuplicateAccountError,
        InvalidAccountError,
        AccountStorageError,
        OSError,
    ],
)
def test_creation_failure_prevents_credential_persistence(
    workflow,
    error,
):
    coordinator, deps, _ = workflow

    deps.resolve_add.return_value.execute.side_effect = (
        error("private-error-detail")
    )

    coordinator.create()

    deps.resolve_wordpress.assert_not_called()
    deps.save_facebook.assert_not_called()
    deps.save_instagram.assert_not_called()
    deps.resolve_remove.assert_not_called()
    deps.refresh.assert_not_called()
    deps.changed.assert_not_called()

    deps.form.take_instagram_access_token.assert_called_once_with()
    deps.status.show_error.assert_called_once_with()

    deps.notify.assert_called_once_with(
        NotificationSeverity.ERROR,
        "Account creation failed",
        "The account creation did not complete successfully.",
    )


@pytest.mark.parametrize(
    "destination",
    [
        PublishingDestination.WORDPRESS,
        PublishingDestination.INSTAGRAM,
    ],
)
def test_credential_failure_preserves_created_account(
    workflow,
    destination,
):
    coordinator, deps, account = workflow

    account.destination = destination
    deps.form.selected_destination.return_value = destination

    if destination == PublishingDestination.WORDPRESS:
        deps.resolve_wordpress.return_value.execute.side_effect = (
            CredentialStorageError("private-error-detail")
        )
    else:
        deps.save_instagram.side_effect = CredentialStorageError(
            "private-error-detail"
        )

    coordinator.create()

    deps.resolve_add.return_value.execute.assert_called_once_with(
        account
    )
    deps.resolve_remove.assert_not_called()
    deps.status.show_success.assert_not_called()

    assert deps.mock_calls[-4:] == [
        call.refresh(),
        call.status.show_error(),
        call.changed(),
        call.notify(
            NotificationSeverity.WARNING,
            "Account added with credential warning",
            "The account was added, but credentials could not be saved.",
        ),
    ]


@pytest.mark.parametrize(
    "rollback_error, incomplete",
    [
        (None, False),
        (AccountNotFoundError, False),
        (AccountStorageError, True),
        (OSError, True),
    ],
)
def test_facebook_credential_failure_rolls_back_creation(
    workflow,
    rollback_error,
    incomplete,
):
    coordinator, deps, account = workflow

    account.destination = PublishingDestination.FACEBOOK
    deps.form.selected_destination.return_value = account.destination

    deps.save_facebook.side_effect = CredentialStorageError(
        "private-error-detail"
    )

    if rollback_error is not None:
        deps.resolve_remove.return_value.execute.side_effect = (
            rollback_error("private-rollback-detail")
        )

    coordinator.create()

    deps.resolve_add.return_value.execute.assert_called_once_with(
        account
    )
    deps.resolve_remove.return_value.execute.assert_called_once_with(
        account
    )

    deps.status.show_success.assert_not_called()

    title = (
        "Account creation incomplete"
        if incomplete
        else "Account creation failed"
    )

    message = (
        "Credentials could not be saved, "
        "and account rollback could not be confirmed."
        if incomplete
        else "The account was removed after "
        "credential storage failed."
    )

    assert deps.mock_calls[-4:] == [
        call.refresh(),
        call.status.show_error(),
        call.changed(),
        call.notify(
            NotificationSeverity.ERROR,
            title,
            message,
        ),
    ]


def test_wordpress_creation_without_optional_credential_service(
    workflow,
):
    coordinator, deps, account = workflow

    deps.resolve_wordpress.return_value = None

    coordinator.create()

    deps.resolve_add.return_value.execute.assert_called_once_with(
        account
    )
    deps.resolve_remove.assert_not_called()
    deps.status.show_success.assert_called_once_with()


def test_services_are_resolved_dynamically(workflow):
    coordinator, deps, account = workflow

    original_add = deps.resolve_add.return_value
    original_wordpress = deps.resolve_wordpress.return_value

    replacement_add = Mock()
    replacement_wordpress = Mock()

    deps.resolve_add.return_value = replacement_add
    deps.resolve_wordpress.return_value = replacement_wordpress

    coordinator.create()

    original_add.execute.assert_not_called()
    original_wordpress.execute.assert_not_called()

    replacement_add.execute.assert_called_once_with(account)
    replacement_wordpress.execute.assert_called_once_with(
        account,
        "test-password",
    )


def test_instagram_token_is_cleared_before_account_persistence(
    workflow,
):
    coordinator, deps, account = workflow

    account.destination = PublishingDestination.INSTAGRAM
    deps.form.selected_destination.return_value = account.destination

    def execute(candidate):
        assert candidate is account
        deps.form.take_instagram_access_token.assert_called_once_with()

    deps.resolve_add.return_value.execute.side_effect = execute

    coordinator.create()

    deps.resolve_add.return_value.execute.assert_called_once_with(
        account
    )
    deps.save_instagram.assert_called_once_with(
        account,
        "test-token",
    )

def test_user_token_save_failure_preserves_created_account(
    workflow,
):
    coordinator, deps, account = workflow

    account.destination = PublishingDestination.FACEBOOK

    deps.form.selected_destination.return_value = (
        PublishingDestination.FACEBOOK
    )

    deps.save_facebook_user.side_effect = CredentialStorageError(
        "Sensitive storage diagnostic"
    )

    coordinator.create()

    deps.save_facebook.assert_called_once_with(account)

    deps.save_facebook_user.assert_called_once_with(
        account,
        "test-user-token",
    )

    deps.resolve_remove.assert_not_called()

    deps.status.show_error.assert_called_once_with()
    deps.status.show_success.assert_not_called()

    deps.notify.assert_called_once_with(
        NotificationSeverity.WARNING,
        "Account added with credential warning",
        "The account was added, but the Facebook User "
        "access token could not be saved.",
    )

def test_instagram_creation_saves_discovery_token(workflow):
    coordinator, deps, account = workflow

    account.destination = PublishingDestination.INSTAGRAM
    deps.form.selected_destination.return_value = account.destination

    deps.form.instagram_user_access_token_for_save.return_value = (
        "discovery-token"
    )

    coordinator.create()

    deps.save_instagram.assert_called_once_with(
        account,
        "test-token",
    )

    deps.save_instagram_user.assert_called_once_with(
        account,
        "discovery-token",
    )

    assert deps.mock_calls.index(
        call.form.instagram_user_access_token_for_save()
    ) < deps.mock_calls.index(
        call.form.take_instagram_access_token()
    )


def test_instagram_discovery_save_failure_preserves_created_account(
    workflow,
):
    coordinator, deps, account = workflow

    account.destination = PublishingDestination.INSTAGRAM
    deps.form.selected_destination.return_value = account.destination

    deps.form.instagram_user_access_token_for_save.return_value = (
        "discovery-token"
    )

    deps.save_instagram_user.side_effect = CredentialStorageError(
        "Sensitive storage failure"
    )

    coordinator.create()

    deps.save_instagram.assert_called_once_with(
        account,
        "test-token",
    )

    deps.resolve_remove.assert_not_called()
    deps.status.show_success.assert_not_called()

    deps.notify.assert_called_once_with(
        NotificationSeverity.WARNING,
        "Account added with credential warning",
        "The account was added, but the Instagram User "
        "access token could not be saved.",
    )