"""Independent tests for Facebook credential update transactions."""

from unittest.mock import Mock

import pytest

from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.repositories.errors import AccountStorageError
from socialflow.modules.accounts.services.credential_errors import CredentialStorageError
from socialflow.modules.accounts.views.accounts_page.facebook_credential_transaction import (
    FacebookCredentialTransaction,
    FacebookCredentialUpdateState,
)


@pytest.fixture
def workflow():
    deps = Mock()

    deps.form.selected_facebook_page_token.return_value = ""
    deps.get_credentials.execute.return_value = "previous-token"
    deps.resolve_get.return_value = deps.get_credentials
    deps.resolve_save.return_value = deps.save_credentials
    deps.resolve_delete.return_value = deps.delete_credentials
    deps.resolve_list.return_value = deps.list_accounts

    transaction = FacebookCredentialTransaction(
        account_form=deps.form,
        account_status=deps.status,
        refresh_accounts=deps.refresh,
        accounts_changed=deps.changed,
        notify_outcome=deps.notify,
        list_accounts=deps.resolve_list,
        get_facebook_credentials=deps.resolve_get,
        save_facebook_credentials=deps.resolve_save,
        delete_facebook_credentials=deps.resolve_delete,
        save_selected_facebook_page_token=deps.save_selected,
    )

    current = Mock()
    current.destination = PublishingDestination.FACEBOOK
    current.facebook_config.page_id = "old-page"

    updated = Mock()
    updated.destination = PublishingDestination.FACEBOOK
    updated.facebook_config.page_id = "new-page"

    deps.list_accounts.execute.return_value = [current]

    return transaction, deps, current, updated


def test_state_is_operation_scoped_and_hides_credentials(workflow):
    transaction, deps, current, updated = workflow

    current.destination = PublishingDestination.WORDPRESS
    updated.destination = PublishingDestination.WORDPRESS

    first = transaction.prepare(current, updated)
    second = transaction.prepare(current, updated)

    assert isinstance(first, FacebookCredentialUpdateState)
    assert isinstance(second, FacebookCredentialUpdateState)
    assert first is not second

    first.previous_facebook_token = "secret-token"

    assert second.previous_facebook_token is None
    assert "secret-token" not in repr(first)

    deps.resolve_get.assert_not_called()
    deps.resolve_save.assert_not_called()
    deps.resolve_delete.assert_not_called()
    deps.save_selected.assert_not_called()


def test_unchanged_facebook_page_preserves_credentials(workflow):
    transaction, deps, current, updated = workflow

    updated.facebook_config.page_id = current.facebook_config.page_id

    state = transaction.prepare(current, updated)

    assert state is not None
    assert state.previous_facebook_token is None
    assert not state.old_facebook_token_deleted
    assert not state.replacement_facebook_token_saved

    deps.get_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.save_selected.assert_not_called()


def test_page_change_without_replacement_preserves_rollback_token(workflow):
    transaction, deps, current, updated = workflow

    state = transaction.prepare(current, updated)

    assert state is not None
    assert state.previous_facebook_token == "previous-token"
    assert state.old_facebook_token_deleted
    assert not state.replacement_facebook_token_saved

    deps.delete_credentials.execute.assert_called_once_with(current)
    deps.save_selected.assert_not_called()
    deps.notify.assert_not_called()


@pytest.mark.parametrize(
    "missing_service",
    ["resolve_save", "resolve_delete"],
)
def test_page_change_rejects_missing_credential_service(
    workflow,
    missing_service,
):
    transaction, deps, current, updated = workflow

    getattr(deps, missing_service).return_value = None

    assert transaction.prepare(current, updated) is None

    deps.delete_credentials.execute.assert_not_called()
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


@pytest.mark.parametrize(
    "failing_service",
    ["get_credentials", "delete_credentials"],
)
def test_preparation_reports_credential_failure(
    workflow,
    failing_service,
):
    transaction, deps, current, updated = workflow

    getattr(deps, failing_service).execute.side_effect = (
        CredentialStorageError("storage failure")
    )

    assert transaction.prepare(current, updated) is None

    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()
    deps.save_selected.assert_not_called()


def test_rollback_without_credential_changes_is_noop(workflow):
    transaction, deps, current, _ = workflow

    state = FacebookCredentialUpdateState()

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is True

    deps.list_accounts.execute.assert_not_called()
    deps.save_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.notify.assert_not_called()


@pytest.mark.parametrize("previous_token", [None, "previous-token"])
def test_replacement_rollback_uses_previous_credential_state(
    workflow,
    previous_token,
):
    transaction, deps, current, updated = workflow

    state = FacebookCredentialUpdateState(
        previous_facebook_token=previous_token,
        replacement_facebook_token_saved=True,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is True

    deps.list_accounts.execute.assert_called_once_with()

    if previous_token is None:
        deps.delete_credentials.execute.assert_called_once_with(updated)
        deps.save_credentials.execute.assert_not_called()
    else:
        deps.save_credentials.execute.assert_called_once_with(
            current,
            previous_token,
        )
        deps.delete_credentials.execute.assert_not_called()

    deps.notify.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    [AccountStorageError, OSError],
)
def test_rollback_preserves_replacement_when_persisted_state_is_unknown(
    workflow,
    failure,
):
    transaction, deps, current, updated = workflow

    deps.list_accounts.execute.side_effect = failure("read failure")

    state = FacebookCredentialUpdateState(
        replacement_facebook_token_saved=True,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.save_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


def test_rollback_preserves_replacement_when_account_is_missing(workflow):
    transaction, deps, current, updated = workflow

    deps.list_accounts.execute.return_value = []

    state = FacebookCredentialUpdateState(
        replacement_facebook_token_saved=True,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.save_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


def test_rollback_preserves_replacement_after_persisted_conversion(workflow):
    transaction, deps, current, updated = workflow

    current.destination = PublishingDestination.WORDPRESS
    updated.id = current.id

    deps.list_accounts.execute.return_value = [updated]

    state = FacebookCredentialUpdateState(
        replacement_facebook_token_saved=True,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.save_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.refresh.assert_called_once_with()
    deps.changed.assert_called_once_with()
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


def test_rollback_restores_deleted_previous_token(workflow):
    transaction, deps, current, _ = workflow

    state = FacebookCredentialUpdateState(
        previous_facebook_token="previous-token",
        old_facebook_token_deleted=True,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is True

    deps.save_credentials.execute.assert_called_once_with(
        current,
        "previous-token",
    )

    deps.list_accounts.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()


@pytest.mark.parametrize(
    "replacement_saved",
    [False, True],
)
def test_rollback_reports_missing_restore_service(
    workflow,
    replacement_saved,
):
    transaction, deps, current, updated = workflow

    deps.resolve_save.return_value = None

    state = FacebookCredentialUpdateState(
        previous_facebook_token="previous-token",
        old_facebook_token_deleted=not replacement_saved,
        replacement_facebook_token_saved=replacement_saved,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.save_credentials.execute.assert_not_called()
    deps.delete_credentials.execute.assert_not_called()
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


@pytest.mark.parametrize(
    "replacement_saved",
    [False, True],
)
def test_rollback_reports_restore_failure(
    workflow,
    replacement_saved,
):
    transaction, deps, current, updated = workflow

    deps.save_credentials.execute.side_effect = (
        CredentialStorageError("restore failure")
    )

    state = FacebookCredentialUpdateState(
        previous_facebook_token="previous-token",
        old_facebook_token_deleted=not replacement_saved,
        replacement_facebook_token_saved=replacement_saved,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.save_credentials.execute.assert_called_once_with(
        current,
        "previous-token",
    )

    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()


def test_rollback_reports_replacement_deletion_failure(workflow):
    transaction, deps, current, updated = workflow

    deps.delete_credentials.execute.side_effect = (
        CredentialStorageError("delete failure")
    )

    state = FacebookCredentialUpdateState(
        replacement_facebook_token_saved=True,
        facebook_account=updated,
    )

    assert transaction.rollback_after_update_failure(
        current,
        state,
    ) is False

    deps.delete_credentials.execute.assert_called_once_with(updated)
    deps.status.show_error.assert_called_once_with()
    deps.notify.assert_called_once()
