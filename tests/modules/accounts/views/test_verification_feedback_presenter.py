"""Independent tests for account verification feedback presentation."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from socialflow.application.notifications.notification import (
    NotificationSeverity,
)
from socialflow.core.destination import PublishingDestination
from socialflow.modules.accounts.models.connection_result import (
    ConnectionResult,
)
from socialflow.modules.accounts.views.accounts_page.verification_feedback import (
    VerificationFeedbackPresenter,
)
from socialflow.modules.accounts.models.connection_status import (
    ConnectionStatus,
)


DESTINATION = PublishingDestination.WORDPRESS
PROVIDER = "WordPress"


@pytest.fixture
def environment():
    status = Mock()
    status.verification_context = None
    status.presentation_generation = 10
    status.bind_verification_context.return_value = 11

    account_list = Mock()
    selected_item = object()
    account_list.selectedItems.return_value = [selected_item]
    account_list.currentItem.return_value = selected_item
    account_list.selected_account.return_value = object()

    dependencies = {
        "account_status": status,
        "notify": Mock(),
        "account_exists": Mock(return_value=True),
        "credential_revision_matches": Mock(return_value=True),
        "account_is_selected": Mock(return_value=True),
        "account_list": account_list,
        "credential_key": Mock(return_value="credential-key"),
        "read_credential_revision": Mock(return_value=7),
        "credential_tracking_enabled": Mock(return_value=False),
        "active_credential_context": Mock(
            return_value=("credential-key", 7),
        ),
    }

    return SimpleNamespace(
        presenter=VerificationFeedbackPresenter(**dependencies),
        **dependencies,
    )


def deliver(environment, outcome):
    if outcome == "error":
        environment.presenter.present_error(
            DESTINATION,
            PROVIDER,
        )
        return

    result = Mock(spec=ConnectionResult)
    result.is_connected = outcome == "success"
    result.message = "PRIVATE_PROVIDER_DIAGNOSTIC"

    environment.presenter.present_result(
        DESTINATION,
        PROVIDER,
        result,
    )


def assert_no_inline_feedback(environment):
    environment.account_status.show_connection_result.assert_not_called()
    environment.account_status.show_connection_error.assert_not_called()


@pytest.mark.parametrize("outcome", ["success", "failure", "error"])
def test_missing_account_rejects_outcome(environment, outcome):
    environment.account_exists.return_value = False

    deliver(environment, outcome)

    environment.account_exists.assert_called_once_with(DESTINATION)
    environment.credential_revision_matches.assert_not_called()
    environment.account_is_selected.assert_not_called()
    environment.notify.assert_not_called()
    assert_no_inline_feedback(environment)


@pytest.mark.parametrize("outcome", ["success", "failure", "error"])
def test_stale_revision_rejects_outcome(environment, outcome):
    environment.credential_revision_matches.return_value = False

    deliver(environment, outcome)

    environment.credential_revision_matches.assert_called_once_with()
    environment.account_is_selected.assert_not_called()
    environment.notify.assert_not_called()
    assert_no_inline_feedback(environment)


@pytest.mark.parametrize(
    ("outcome", "severity", "title"),
    [
        (
            "success",
            NotificationSeverity.SUCCESS,
            "WordPress connection verified",
        ),
        (
            "failure",
            NotificationSeverity.ERROR,
            "WordPress verification failed",
        ),
        (
            "error",
            NotificationSeverity.ERROR,
            "WordPress verification error",
        ),
    ],
)
def test_accepted_outcome_notifies_safely(
    environment,
    outcome,
    severity,
    title,
):
    deliver(environment, outcome)

    environment.notify.assert_called_once()
    notification = environment.notify.call_args.args[0]

    assert notification.severity == severity
    assert notification.title == title
    assert notification.source == "accounts"
    assert "PRIVATE_PROVIDER_DIAGNOSTIC" not in notification.message

    assert environment.credential_revision_matches.call_count == 2

    if outcome == "error":
        environment.account_status.show_connection_error.assert_called_once_with(
            "An unexpected error occurred while verifying "
            "the WordPress account connection."
        )
        environment.account_status.show_connection_result.assert_not_called()
    else:
        environment.account_status.show_connection_result.assert_called_once()
        feedback = (
            environment.account_status
            .show_connection_result.call_args.args[0]
        )

        expected = (
            "The WordPress account connection is working."
            if outcome == "success"
            else "The WordPress account connection could not be verified."
        )

        assert feedback.message == expected
        environment.account_status.show_connection_error.assert_not_called()


@pytest.mark.parametrize("outcome", ["success", "failure", "error"])
def test_unselected_account_only_notifies(environment, outcome):
    environment.account_is_selected.return_value = False

    deliver(environment, outcome)

    environment.notify.assert_called_once()
    environment.credential_revision_matches.assert_called_once_with()
    assert_no_inline_feedback(environment)


@pytest.mark.parametrize("outcome", ["success", "failure", "error"])
def test_second_revision_check_protects_inline_feedback(
    environment,
    outcome,
):
    environment.credential_revision_matches.side_effect = [
        True,
        False,
    ]

    deliver(environment, outcome)

    assert environment.credential_revision_matches.call_count == 2
    environment.notify.assert_called_once()
    assert_no_inline_feedback(environment)


def displayed_context():
    return SimpleNamespace(
        credential_key="credential-key",
        credential_revision=7,
        presentation_id=11,
    )


def test_revision_event_without_context_is_ignored(environment):
    environment.presenter.credential_revision_changed(
        "credential-key",
        8,
    )

    environment.read_credential_revision.assert_not_called()
    environment.account_status.invalidate_verification_context.assert_not_called()


def test_unrelated_revision_event_is_ignored(environment):
    environment.account_status.verification_context = displayed_context()

    environment.presenter.credential_revision_changed(
        "unrelated-key",
        8,
    )

    environment.read_credential_revision.assert_not_called()
    environment.account_status.invalidate_verification_context.assert_not_called()


@pytest.mark.parametrize("event_revision", [0, 7, 100])
def test_revision_event_uses_authoritative_revision(
    environment,
    event_revision,
):
    environment.account_status.verification_context = displayed_context()

    environment.presenter.credential_revision_changed(
        "credential-key",
        event_revision,
    )

    environment.read_credential_revision.assert_called_once_with(
        "credential-key",
    )
    environment.account_status.invalidate_verification_context.assert_not_called()


@pytest.mark.parametrize("current_revision", [None, 6, 8])
def test_changed_revision_invalidates_captured_context(
    environment,
    current_revision,
):
    environment.account_status.verification_context = displayed_context()
    environment.read_credential_revision.return_value = current_revision

    environment.presenter.credential_revision_changed(
        "credential-key",
        7,
    )

    environment.account_status.invalidate_verification_context.assert_called_once_with(
        11,
    )


def test_revision_lookup_cannot_invalidate_newer_presentation(environment):
    environment.account_status.verification_context = displayed_context()

    def read_revision(key):
        environment.account_status.verification_context = SimpleNamespace(
            credential_key=key,
            credential_revision=8,
            presentation_id=12,
        )
        return 8

    environment.read_credential_revision.side_effect = read_revision

    environment.presenter.credential_revision_changed(
        "credential-key",
        8,
    )

    environment.account_status.invalidate_verification_context.assert_called_once_with(
        11,
    )


def test_matching_selection_preserves_context(environment):
    environment.account_status.verification_context = displayed_context()

    environment.presenter.reconcile_selection()

    environment.account_status.invalidate_verification_context.assert_not_called()


@pytest.mark.parametrize(
    "selection",
    [
        "empty",
        "missing-account",
        "different-current-item",
        "different-credential",
    ],
)
def test_invalid_selection_invalidates_context(environment, selection):
    environment.account_status.verification_context = displayed_context()

    if selection == "empty":
        environment.account_list.selectedItems.return_value = []
    elif selection == "missing-account":
        environment.account_list.selected_account.return_value = None
    elif selection == "different-current-item":
        environment.account_list.currentItem.return_value = object()
    else:
        environment.credential_key.return_value = "other-key"

    environment.presenter.reconcile_selection()

    environment.account_status.invalidate_verification_context.assert_called_once_with(
        11,
    )


@pytest.mark.parametrize(
    ("tracking", "context"),
    [
        (False, ("credential-key", 7)),
        (True, (None, 7)),
        (True, ("credential-key", None)),
    ],
)
def test_incomplete_or_disabled_tracking_does_not_bind(
    environment,
    tracking,
    context,
):
    environment.credential_tracking_enabled.return_value = tracking
    environment.active_credential_context.return_value = context

    present = Mock()

    environment.presenter.present_feedback(
        present,
        "safe feedback",
    )

    present.assert_called_once_with("safe feedback")
    environment.account_status.bind_verification_context.assert_not_called()
    environment.read_credential_revision.assert_not_called()


def test_feedback_binds_original_context_and_generation(environment):
    environment.credential_tracking_enabled.return_value = True

    def present(feedback):
        assert feedback == "safe feedback"
        environment.account_status.presentation_generation = 11
        environment.active_credential_context.return_value = (
            "new-key",
            8,
        )

    environment.presenter.present_feedback(
        present,
        "safe feedback",
    )

    environment.account_status.bind_verification_context.assert_called_once_with(
        "credential-key",
        7,
        expected_generation=11,
    )
    environment.read_credential_revision.assert_called_once_with(
        "credential-key",
    )
    environment.account_status.invalidate_verification_context.assert_not_called()


def test_failed_context_binding_stops_reconciliation(environment):
    environment.credential_tracking_enabled.return_value = True
    environment.account_status.bind_verification_context.return_value = None

    present = Mock()

    environment.presenter.present_feedback(
        present,
        "safe feedback",
    )

    present.assert_called_once_with("safe feedback")
    environment.account_list.selectedItems.assert_not_called()
    environment.read_credential_revision.assert_not_called()
    environment.account_status.invalidate_verification_context.assert_not_called()


@pytest.mark.parametrize("current_revision", [None, 6, 8])
def test_revision_changed_during_presentation_invalidates_feedback(
    environment,
    current_revision,
):
    environment.credential_tracking_enabled.return_value = True
    environment.read_credential_revision.return_value = current_revision

    environment.presenter.present_feedback(
        Mock(),
        "safe feedback",
    )

    environment.account_status.invalidate_verification_context.assert_called_once_with(
        11,
    )

@pytest.mark.parametrize(
    "status",
    [
        ConnectionStatus.UNREACHABLE,
        ConnectionStatus.ERROR,
    ],
)
def test_instagram_noncredential_failure_keeps_generic_feedback(
    environment,
    status,
):
    environment.presenter.present_result(
        PublishingDestination.INSTAGRAM,
        "Instagram",
        ConnectionResult(
            status=status,
            message="PRIVATE_PROVIDER_DIAGNOSTIC",
        ),
    )

    expected = (
        "The Instagram account connection could not be verified."
    )

    environment.notify.assert_called_once()

    notification = environment.notify.call_args.args[0]

    assert notification.severity == NotificationSeverity.ERROR
    assert notification.message == expected
    assert "PRIVATE_PROVIDER_DIAGNOSTIC" not in notification.message

    feedback = (
        environment.account_status
        .show_connection_result.call_args.args[0]
    )

    assert feedback.status == status
    assert feedback.message == expected