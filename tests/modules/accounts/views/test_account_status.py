from socialflow.modules.accounts.views.account_status import AccountStatus


def test_account_status_is_empty_by_default(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    assert status.text() == ""
    assert status.property("status") == ""


def test_account_status_can_show_success(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_success()

    assert status.text() == "Account added."
    assert status.property("status") == "success"


def test_account_status_can_show_error(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_error()

    assert status.text() == "Account could not be added."
    assert status.property("status") == "error"


def test_account_status_can_be_cleared(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_success()
    status.clear_status()

    assert status.text() == ""
    assert status.property("status") == ""

def test_account_status_can_show_removed(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_removed()

    assert status.text() == "Account removed."
    assert status.property("status") == "success"

def test_account_status_can_show_remove_error(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_remove_error()

    assert status.text() == "Account could not be removed."
    assert status.property("status") == "error"

def test_account_status_can_show_updated(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_updated()

    assert status.text() == "Account updated."
    assert status.property("status") == "success"

import pytest


@pytest.mark.parametrize(
    ("method_name", "message", "expected_status"),
    [
        ("show_info", "Account information loaded.", "info"),
        ("show_progress", "Discovering Facebook Pages...", "progress"),
        ("show_warning", "Connection needs attention.", "warning"),
        ("show_success_message", "Facebook Page discovered.", "success"),
        ("show_error_message", "Facebook access token expired.", "error"),
    ],
)
def test_account_status_supports_custom_notifications(
    qtbot,
    method_name: str,
    message: str,
    expected_status: str,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    getattr(status, method_name)(message)

    assert status.text() == message
    assert status.property("status") == expected_status


def test_account_status_can_clear_custom_notification(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_error_message("Facebook access token expired.")
    status.clear_status()

    assert status.text() == ""
    assert status.property("status") == ""

@pytest.mark.parametrize(
    ("method_name", "expected_color"),
    [
        ("show_success", "#166534"),
        ("show_error", "#991b1b"),
        ("show_warning", "#92400e"),
        ("show_info", "#1e40af"),
        ("show_progress", "#374151"),
    ],
)
def test_account_status_applies_visual_style(
    qtbot,
    method_name: str,
    expected_color: str,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    if method_name in ("show_success", "show_error"):
        getattr(status, method_name)()
    else:
        getattr(status, method_name)("Test notification")

    assert expected_color in status.styleSheet()
    assert "border-radius: 6px" in status.styleSheet()


def test_account_status_clears_visual_style(qtbot) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_error_message("Connection failed.")

    assert status.styleSheet() != ""

    status.clear_status()

    assert status.styleSheet() == ""
    assert status.text() == ""
    assert status.property("status") == ""


def test_account_status_has_no_initial_verification_context(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    assert status.verification_context is None


def test_account_status_can_bind_verification_context(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Connection failed.")

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    context = status.verification_context

    assert context is not None
    assert context.credential_key == "account-key"
    assert context.credential_revision == 3
    assert context.presentation_id == presentation_id
    assert status.text() == "Connection failed."
    assert status.property("status") == "error"


@pytest.mark.parametrize(
    ("method_name", "arguments"),
    [
        ("show_success", ()),
        ("show_error", ()),
        ("show_removed", ()),
        ("show_remove_error", ()),
        ("show_updated", ()),
        ("clear_status", ()),
        ("show_info", ("Information.",)),
        ("show_progress", ("Operation in progress.",)),
        ("show_warning", ("Warning.",)),
        ("show_success_message", ("Operation succeeded.",)),
        ("show_error_message", ("Operation failed.",)),
        ("show_connection_error", ("New connection error.",)),
    ],
)
def test_account_status_releases_verification_ownership(
    qtbot,
    method_name,
    arguments,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Previous verification.")

    status.bind_verification_context(
        "account-key",
        3,
    )

    assert status.verification_context is not None

    getattr(status, method_name)(*arguments)

    assert status.verification_context is None


def test_account_status_replaces_verification_ownership(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("First verification.")

    first_id = status.bind_verification_context(
        "account-key",
        3,
    )

    status.show_connection_error("Second verification.")

    second_id = status.bind_verification_context(
        "account-key",
        4,
    )

    assert second_id != first_id

    context = status.verification_context

    assert context is not None
    assert context.credential_key == "account-key"
    assert context.credential_revision == 4
    assert context.presentation_id == second_id
    assert status.text() == "Second verification."


def test_account_status_invalidates_current_verification(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Obsolete verification.")

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    assert status.invalidate_verification_context(
        presentation_id
    ) is True

    assert status.verification_context is None
    assert status.text() == ""
    assert status.property("status") == ""
    assert status.styleSheet() == ""


def test_account_status_rejects_obsolete_presentation_identity(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("First verification.")

    first_id = status.bind_verification_context(
        "account-key",
        3,
    )

    status.show_connection_error("Newer verification.")

    second_id = status.bind_verification_context(
        "account-key",
        4,
    )

    previous_context = status.verification_context

    assert status.invalidate_verification_context(
        first_id
    ) is False

    assert status.verification_context == previous_context
    assert previous_context.presentation_id == second_id
    assert status.text() == "Newer verification."
    assert status.property("status") == "error"


def test_account_status_preserves_newer_operation_feedback(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Previous verification.")

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    status.show_updated()

    assert status.invalidate_verification_context(
        presentation_id
    ) is False

    assert status.verification_context is None
    assert status.text() == "Account updated."
    assert status.property("status") == "success"


def test_account_status_repeated_invalidation_is_harmless(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Previous verification.")

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    assert status.invalidate_verification_context(
        presentation_id
    ) is True

    assert status.invalidate_verification_context(
        presentation_id
    ) is False

    assert status.verification_context is None
    assert status.text() == ""
    assert status.property("status") == ""


@pytest.mark.parametrize(
    ("method_name", "arguments"),
    [
        ("show_success", ()),
        ("show_error", ()),
        ("show_removed", ()),
        ("show_remove_error", ()),
        ("show_updated", ()),
        ("clear_status", ()),
        ("show_info", ("Information.",)),
        ("show_progress", ("Operation in progress.",)),
        ("show_warning", ("Warning.",)),
        ("show_success_message", ("Operation succeeded.",)),
        ("show_error_message", ("Operation failed.",)),
        ("show_connection_error", ("Connection error.",)),
    ],
)
def test_account_status_advances_presentation_generation(
    qtbot,
    method_name,
    arguments,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    previous_generation = status.presentation_generation

    getattr(status, method_name)(*arguments)

    assert status.presentation_generation == (
        previous_generation + 1
    )


def test_account_status_identical_feedback_advances_generation(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_info("Identical feedback.")

    first_generation = status.presentation_generation

    status.show_info("Identical feedback.")

    assert status.presentation_generation == (
        first_generation + 1
    )


def test_account_status_binding_preserves_generation(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Verification failed.")

    generation = status.presentation_generation

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
        expected_generation=generation,
    )

    assert presentation_id is not None
    assert status.presentation_generation == generation
    assert status.verification_context is not None
    assert (
        status.verification_context.presentation_id
        == presentation_id
    )


def test_account_status_rejects_obsolete_generation(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Verification failed.")

    generation = status.presentation_generation

    status.show_updated()

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
        expected_generation=generation,
    )

    assert presentation_id is None
    assert status.verification_context is None
    assert status.text() == "Account updated."
    assert status.property("status") == "success"


def test_account_status_obsolete_generation_preserves_newer_context(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("First verification.")

    first_generation = status.presentation_generation

    status.show_connection_error("Second verification.")

    second_generation = status.presentation_generation

    second_id = status.bind_verification_context(
        "newer-account-key",
        7,
        expected_generation=second_generation,
    )

    assert second_id is not None

    newer_context = status.verification_context

    rejected_id = status.bind_verification_context(
        "original-account-key",
        3,
        expected_generation=first_generation,
    )

    assert rejected_id is None
    assert status.verification_context == newer_context
    assert status.presentation_generation == second_generation
    assert status.text() == "Second verification."


def test_account_status_invalidation_advances_generation(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Obsolete verification.")

    generation = status.presentation_generation

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
        expected_generation=generation,
    )

    assert presentation_id is not None

    assert status.invalidate_verification_context(
        presentation_id
    ) is True

    assert status.presentation_generation == generation + 1
    assert status.verification_context is None
    assert status.text() == ""


def test_account_status_rejected_invalidation_preserves_generation(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Previous verification.")

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    status.show_updated()

    generation = status.presentation_generation

    assert status.invalidate_verification_context(
        presentation_id
    ) is False

    assert status.presentation_generation == generation
    assert status.text() == "Account updated."
    assert status.property("status") == "success"

def test_manual_dismissal_releases_verification_ownership(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error("Connection failed.")

    generation = status.presentation_generation

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
        expected_generation=generation,
    )

    status.dismiss_button.click()

    assert status.text() == ""
    assert status.property("status") == ""
    assert status.isHidden()
    assert status.verification_context is None
    assert status.presentation_generation == generation + 1
    assert not status._dismissal_timer.is_active

    assert status.invalidate_verification_context(
        presentation_id
    ) is False


def test_automatic_dismissal_releases_verification_ownership(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal."
        "get_notification_timeout_ms",
        lambda _severity: 25,
    )

    status = AccountStatus()
    qtbot.addWidget(status)

    with qtbot.waitSignal(
        status._dismissal_timer.expired,
        timeout=1000,
    ):
        status.show_connection_error(
            "Connection failed."
        )

        generation = status.presentation_generation

        status.bind_verification_context(
            "account-key",
            3,
            expected_generation=generation,
        )

    assert status.text() == ""
    assert status.verification_context is None
    assert status.presentation_generation == generation + 1

    assert status.bind_verification_context(
        "account-key",
        3,
        expected_generation=generation,
    ) is None


def test_replacement_timer_preserves_newer_verification_ownership(
    qtbot,
    monkeypatch,
) -> None:
    from socialflow.application.notifications.notification import (
        NotificationSeverity,
    )

    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal."
        "get_notification_timeout_ms",
        lambda severity: (
            25
            if severity is NotificationSeverity.SUCCESS
            else 10_000
        ),
    )

    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_success()

    status.show_connection_error(
        "New verification feedback."
    )

    generation = status.presentation_generation

    status.bind_verification_context(
        "new-account-key",
        7,
        expected_generation=generation,
    )

    context = status.verification_context

    qtbot.wait(75)

    assert context is not None
    assert status.verification_context == context
    assert status.presentation_generation == generation
    assert status.text() == "New verification feedback."
    assert status._dismissal_timer.is_active

    status.clear_status()


def test_invalidation_cancels_inline_dismissal_timer(
    qtbot,
) -> None:
    status = AccountStatus()
    qtbot.addWidget(status)

    status.show_connection_error(
        "Old verification feedback."
    )

    presentation_id = status.bind_verification_context(
        "account-key",
        3,
    )

    assert status._dismissal_timer.is_active

    assert status.invalidate_verification_context(
        presentation_id
    ) is True

    assert status.text() == ""
    assert status.verification_context is None
    assert not status._dismissal_timer.is_active