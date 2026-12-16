"""Regression tests for displayed credential revision events."""

from unittest.mock import Mock

import pytest

from socialflow.modules.accounts.views.accounts_page.verification import (
    VerificationCoordinator,
)
from socialflow.modules.accounts.views.account_status import AccountStatus


CREDENTIAL_KEY = "wordpress:account-1:application_password"
UNRELATED_KEY = "wordpress:account-2:application_password"
SECRET = "sensitive-revision-provider-error"


@pytest.fixture
def event_context(qtbot):
    """Create an isolated coordinator event processing boundary."""
    status = AccountStatus()
    qtbot.addWidget(status)

    provider = Mock(return_value=5)

    coordinator = VerificationCoordinator(
        account_list=Mock(),
        account_status=status,
        list_accounts=Mock(),
        verify_button=Mock(),
        wordpress_controller=Mock(return_value=None),
        facebook_controller=Mock(return_value=None),
        instagram_controller=Mock(return_value=None),
        notify=Mock(),
        finished=Mock(),
        update_buttons=Mock(),
        page_is_running=Mock(return_value=False),
        credential_revision_provider=provider,
    )

    return coordinator, status, provider


@pytest.mark.parametrize(
    "scenario",
    [
        "matching_revision",
        "changed_revision",
        "unavailable_revision",
        "provider_exception",
        "unrelated_key",
        "delayed_event",
        "duplicate_event",
        "negative_revision",
        "boolean_revision",
        "string_revision",
        "float_revision",
    ],
)
def test_credential_revision_event_reconciles_displayed_feedback(
    event_context,
    scenario,
):
    coordinator, status, provider = event_context

    status.show_success_message("Verification succeeded.")

    presentation_id = status.bind_verification_context(
        CREDENTIAL_KEY,
        5,
    )

    assert presentation_id is not None

    original_context = status.verification_context
    original_text = status.text()
    original_status = status.property("status")

    event_key = CREDENTIAL_KEY
    event_revision = 6

    if scenario == "matching_revision":
        event_revision = 5

    elif scenario == "changed_revision":
        provider.return_value = 6

    elif scenario == "unavailable_revision":
        provider.return_value = None

    elif scenario == "provider_exception":
        provider.side_effect = OSError(SECRET)

    elif scenario == "unrelated_key":
        event_key = UNRELATED_KEY
        provider.return_value = 6

    elif scenario == "delayed_event":
        event_revision = 3

    elif scenario == "duplicate_event":
        provider.return_value = 6

    elif scenario == "negative_revision":
        provider.return_value = -1

    elif scenario == "boolean_revision":
        provider.return_value = True

    elif scenario == "string_revision":
        provider.return_value = "5"

    elif scenario == "float_revision":
        provider.return_value = 5.0

    else:
        raise AssertionError(scenario)

    coordinator.handle_credential_revision_changed(
        event_key,
        event_revision,
    )

    preserve = scenario in {
        "matching_revision",
        "unrelated_key",
        "delayed_event",
    }

    if preserve:
        assert status.verification_context == original_context
        assert status.text() == original_text
        assert status.property("status") == original_status

    else:
        assert status.verification_context is None
        assert status.text() == ""
        assert status.property("status") == ""

    if scenario == "unrelated_key":
        provider.assert_not_called()

    else:
        provider.assert_called_once_with(CREDENTIAL_KEY)

    assert SECRET not in status.text()

    if scenario == "duplicate_event":
        provider.reset_mock()

        coordinator.handle_credential_revision_changed(
            event_key,
            event_revision,
        )

        assert status.verification_context is None
        assert status.text() == ""
        assert status.property("status") == ""

        provider.assert_not_called()


@pytest.mark.parametrize(
    "feedback_kind",
    [
        "empty",
        "ordinary_success",
        "ordinary_error",
        "ordinary_info",
        "ordinary_progress",
        "ordinary_warning",
    ],
)
def test_credential_revision_event_preserves_unowned_feedback(
    event_context,
    feedback_kind,
):
    coordinator, status, provider = event_context

    if feedback_kind == "empty":
        status.clear_status()

    elif feedback_kind == "ordinary_success":
        status.show_updated()

    elif feedback_kind == "ordinary_error":
        status.show_error()

    elif feedback_kind == "ordinary_info":
        status.show_info("Ordinary information.")

    elif feedback_kind == "ordinary_progress":
        status.show_progress("Ordinary progress.")

    elif feedback_kind == "ordinary_warning":
        status.show_warning("Ordinary warning.")

    else:
        raise AssertionError(feedback_kind)

    assert status.verification_context is None

    original_text = status.text()
    original_status = status.property("status")
    original_generation = status.presentation_generation

    coordinator.handle_credential_revision_changed(
        CREDENTIAL_KEY,
        6,
    )

    assert status.verification_context is None
    assert status.text() == original_text
    assert status.property("status") == original_status

    assert (
        status.presentation_generation
        == original_generation
    )

    provider.assert_not_called()


def test_credential_revision_event_preserves_newer_presentation(
    event_context,
):
    coordinator, status, provider = event_context

    status.show_success_message("Original verification.")

    original_id = status.bind_verification_context(
        CREDENTIAL_KEY,
        5,
    )

    assert original_id is not None

    def read_revision(key):
        assert key == CREDENTIAL_KEY

        status.show_success_message("Newer verification.")

        newer_id = status.bind_verification_context(
            CREDENTIAL_KEY,
            6,
        )

        assert newer_id is not None
        assert newer_id != original_id

        return 6

    provider.side_effect = read_revision

    coordinator.handle_credential_revision_changed(
        CREDENTIAL_KEY,
        6,
    )

    context = status.verification_context

    assert context is not None
    assert context.credential_key == CREDENTIAL_KEY
    assert context.credential_revision == 6
    assert context.presentation_id != original_id

    assert status.text() == "Newer verification."
    assert status.property("status") == "success"

    provider.assert_called_once_with(CREDENTIAL_KEY)


def test_credential_revision_event_preserves_newer_ordinary_feedback(
    event_context,
):
    coordinator, status, provider = event_context

    status.show_success_message("Original verification.")

    presentation_id = status.bind_verification_context(
        CREDENTIAL_KEY,
        5,
    )

    assert presentation_id is not None

    def read_revision(key):
        assert key == CREDENTIAL_KEY

        status.show_updated()

        return 6

    provider.side_effect = read_revision

    coordinator.handle_credential_revision_changed(
        CREDENTIAL_KEY,
        6,
    )

    assert status.verification_context is None
    assert status.text() == "Account updated."
    assert status.property("status") == "success"

    provider.assert_called_once_with(CREDENTIAL_KEY)
