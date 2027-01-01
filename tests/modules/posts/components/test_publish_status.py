from socialflow.modules.posts.components.publish_status import PublishStatus
from socialflow.modules.posts.services.publish_result import PublishResult
from socialflow.modules.accounts.models.account import Account
from socialflow.core.destination import PublishingDestination
from socialflow.modules.posts.services.errors import (
    PublicationOutcomeUnknownError,
)


def test_publish_status_is_empty_by_default(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    assert status.text() == ""
    assert status.property("status") == ""


def test_publish_status_can_show_success(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_success()

    assert status.text() == "Publish request completed."
    assert status.property("status") == "success"


def test_publish_status_can_be_cleared(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_success()
    status.clear_status()

    assert status.text() == ""
    assert status.property("status") == ""

def test_publish_status_can_show_error(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_error()

    assert status.text() == "Publish request failed."
    assert status.property("status") == "error"

def test_publish_status_can_show_successful_results(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    results = (
        PublishResult(
            account=facebook_account,
            succeeded=True,
        ),
        PublishResult(
            account=wordpress_account,
            succeeded=True,
        ),
    )

    status.show_results(results)

    assert status.text() == (
        "Main Facebook — Published\n"
        "Main Website — Published"
    )
    assert status.property("status") == "success"


def test_publish_status_can_show_partial_failure(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    results = (
        PublishResult(
            account=facebook_account,
            succeeded=True,
        ),
        PublishResult(
            account=wordpress_account,
            succeeded=False,
            error=RuntimeError("Publishing failed."),
        ),
    )

    status.show_results(results)

    assert status.text() == (
        "Main Facebook — Published\n"
        "Main Website — Failed: "
        "Publishing failed. Please check the details."
    )
    assert status.property("status") == "error"

from socialflow.modules.posts.services.errors import (
    PublisherNotConfiguredError,
)

def test_publish_status_shows_persistence_warning(qtbot) -> None:
    """Successful publishing with failed history storage shows a warning."""
    status = PublishStatus()
    qtbot.addWidget(status)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=True,
        persistence_error=OSError(
            "Sensitive local filesystem information."
        ),
    )

    status.show_results((result,))

    assert status.text() == (
        "Main Facebook — Published — Warning: local publication "
        "history could not be saved."
    )
    assert status.property("status") == "warning"

    # Raw exception details must not be displayed.
    assert "Sensitive local filesystem information" not in status.text()


def test_publish_status_shows_mixed_success_and_persistence_warning(
    qtbot,
) -> None:
    """A history warning does not turn successful publishing into failure."""
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    results = (
        PublishResult(
            account=facebook_account,
            succeeded=True,
            persistence_error=OSError("History storage failed."),
        ),
        PublishResult(
            account=wordpress_account,
            succeeded=True,
        ),
    )

    status.show_results(results)

    assert status.text() == (
        "Main Facebook — Published — Warning: local publication "
        "history could not be saved.\n"
        "Main Website — Published"
    )
    assert status.property("status") == "warning"


def test_publish_status_prioritizes_remote_failure_over_warning(
    qtbot,
) -> None:
    """A remote publishing failure takes precedence over history warnings."""
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook_account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )
    wordpress_account = Account(
        name="Main Website",
        destination=PublishingDestination.WORDPRESS,
    )

    results = (
        PublishResult(
            account=facebook_account,
            succeeded=True,
            persistence_error=OSError("History storage failed."),
        ),
        PublishResult(
            account=wordpress_account,
            succeeded=False,
            error=RuntimeError("Publishing failed."),
        ),
    )

    status.show_results(results)

    assert status.text() == (
        "Main Facebook — Published — Warning: local publication "
        "history could not be saved.\n"
        "Main Website — Failed: "
        "Publishing failed. Please check the details."
    )
    assert status.property("status") == "error"

def test_publish_status_displays_publishing_error(qtbot) -> None:
    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    status = PublishStatus()
    qtbot.addWidget(status)

    result = PublishResult(
        account=account,
        succeeded=False,
        error=PublisherNotConfiguredError(
            "External publishing is not configured."
        ),
    )

    status.show_results((result,))

    assert status.text() == (
        "Main Facebook — Failed: "
        "Publishing configuration needs attention."
    )
    assert status.property("status") == "error"

def test_show_results_displays_uncertain_publication(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    result = PublishResult(
        account=account,
        succeeded=False,
        error=PublicationOutcomeUnknownError(
            "Sensitive diagnostic information."
        ),
    )

    status.show_results((result,))

    assert "Main Facebook — Unconfirmed" in status.text()
    assert "Publication could not be confirmed." in status.text()
    assert "avoid duplicate posts." in status.text()
    assert "Failed" not in status.text()
    assert "Sensitive diagnostic information." not in status.text()
    assert status.property("status") == "warning"


def test_show_results_preserves_success_with_uncertain_outcome(
    qtbot,
) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Main Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    results = (
        PublishResult(
            account=facebook,
            succeeded=True,
        ),
        PublishResult(
            account=instagram,
            succeeded=False,
            error=PublicationOutcomeUnknownError(
                "Instagram publication could not be confirmed."
            ),
        ),
    )

    status.show_results(results)

    assert "Main Facebook — Published" in status.text()
    assert "Main Instagram — Unconfirmed" in status.text()
    assert "Failed" not in status.text()
    assert status.property("status") == "warning"


def test_confirmed_failure_takes_precedence_over_uncertain_warning(
    qtbot,
) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    wordpress = Account(
        name="Main WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    results = (
        PublishResult(
            account=facebook,
            succeeded=False,
            error=PublicationOutcomeUnknownError(
                "Facebook publication could not be confirmed."
            ),
        ),
        PublishResult(
            account=wordpress,
            succeeded=False,
            error=RuntimeError("WordPress publishing failed."),
        ),
    )

    status.show_results(results)

    assert "Main Facebook — Unconfirmed" in status.text()
    assert "Main WordPress — Failed" in status.text()
    assert status.property("status") == "error"



def test_successful_results_are_automatically_cleared(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal."
        "get_notification_timeout_ms",
        lambda _severity: 25,
    )

    status = PublishStatus()
    qtbot.addWidget(status)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    with qtbot.waitSignal(
        status._dismissal_timer.expired,
        timeout=1000,
    ):
        status.show_results((
            PublishResult(account=account, succeeded=True),
        ))

    assert status.text() == ""
    assert status.property("status") == ""


def test_new_progress_cancels_previous_dismissal(
    qtbot,
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "socialflow.ui.notification_dismissal."
        "get_notification_timeout_ms",
        lambda _severity: 25,
    )

    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_success()
    assert status._dismissal_timer.is_active

    status.set_text("Publishing 0 of 2 accounts...")

    qtbot.wait(75)

    assert status.text() == "Publishing 0 of 2 accounts..."
    assert not status._dismissal_timer.is_active


def test_failed_results_are_not_automatically_cleared(
    qtbot,
) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    account = Account(
        name="Main Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    status.show_results((
        PublishResult(
            account=account,
            succeeded=False,
            error=RuntimeError("Publishing failed."),
        ),
    ))

    assert "Failed" in status.text()
    assert not status._dismissal_timer.is_active



def test_publish_status_uses_success_appearance_and_dismissal(
    qtbot,
) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    facebook = Account(
        name="Facebook",
        destination=PublishingDestination.FACEBOOK,
    )

    instagram = Account(
        name="Instagram",
        destination=PublishingDestination.INSTAGRAM,
    )

    status.show_results((
        PublishResult(account=facebook, succeeded=True),
        PublishResult(account=instagram, succeeded=True),
    ))

    assert status.text() == (
        "Facebook — Published\n"
        "Instagram — Published"
    )
    assert "#dcfce7" in status.styleSheet()
    assert not status.isHidden()
    assert not status.dismiss_button.isHidden()
    assert not status.dismiss_button.icon().isNull()

    status.dismiss_button.click()

    assert status.text() == ""
    assert status.property("status") == ""
    assert status.isHidden()
    assert not status._dismissal_timer.is_active


def test_publish_status_uses_progress_appearance(qtbot) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_success()
    status.set_text("Publishing 0 of 2 accounts...")

    assert status.property("status") == "progress"
    assert "#f3f4f6" in status.styleSheet()
    assert not status.isHidden()
    assert status.dismiss_button.isHidden()
    assert not status._dismissal_timer.is_active


def test_publish_status_uses_persistent_error_appearance(
    qtbot,
) -> None:
    status = PublishStatus()
    qtbot.addWidget(status)

    status.show_error()

    assert status.property("status") == "error"
    assert "#fee2e2" in status.styleSheet()
    assert not status.dismiss_button.isHidden()
    assert not status._dismissal_timer.is_active

    status.dismiss_button.click()

    assert status.text() == ""
    assert status.isHidden()