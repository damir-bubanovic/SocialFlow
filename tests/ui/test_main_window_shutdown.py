"""MainWindow shutdown tests."""

from unittest.mock import PropertyMock, patch
from socialflow.ui.main_window import MainWindow


def test_main_window_defers_close_until_verification_finishes(
    qtbot,
) -> None:
    """The main window closes only after verification finishes."""

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page

    with patch.object(
        type(accounts_page),
        "verification_is_running",
        new_callable=PropertyMock,
    ) as is_running:
        is_running.return_value = True

        window.close()

        assert window.isVisible()
        assert window._close_pending

        is_running.return_value = False

        accounts_page.verification_finished.emit()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=3000,
        )

    assert not window._close_pending


def test_main_window_closes_after_active_verification_finishes(
    qtbot,
) -> None:
    """Closing remains responsive until the real worker finishes."""
    from threading import Event
    from unittest.mock import Mock

    from socialflow.modules.accounts.services.connection_verifier import (
        ConnectionVerifier,
    )
    from socialflow.modules.accounts.models.account import Account
    from socialflow.modules.accounts.models.connection_result import (
        ConnectionResult,
    )
    from socialflow.modules.accounts.models.connection_status import (
        ConnectionStatus,
    )
    from socialflow.core.destination import (
        PublishingDestination,
    )
    from socialflow.modules.accounts.controllers.wordpress_verification_controller import (
        WordPressVerificationController,
    )

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page

    started = Event()
    release = Event()

    verifier = Mock(spec=ConnectionVerifier)

    def verify(_account):
        started.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Test verification was not released.")

        return ConnectionResult(
            status=ConnectionStatus.CONNECTED,
            message="WordPress connection verified.",
        )

    verifier.verify.side_effect = verify

    # Replace the idle controller with one using our controlled verifier.
    controller = WordPressVerificationController(
        verifier,
        parent=accounts_page,
    )
    accounts_page._verification_controller = controller

    controller.finished.connect(
        accounts_page.verification_finished.emit
    )

    account = Account(
        name="Test WordPress",
        destination=PublishingDestination.WORDPRESS,
    )

    try:
        controller.start(account)

        assert started.wait(timeout=2)
        assert accounts_page.verification_is_running

        window.close()

        assert window.isVisible()
        assert window._close_pending

        release.set()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=5000,
        )

        assert not accounts_page.verification_is_running
        verifier.verify.assert_called_once_with(account)

    finally:
        release.set()
        controller.shutdown()


def test_main_window_defers_close_until_publishing_finishes(
    qtbot,
) -> None:
    """Keep the window open until publishing finishes."""

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    posts_page = window.main_content.posts_page

    with patch.object(
        type(posts_page),
        "publishing_is_running",
        new_callable=PropertyMock,
    ) as is_running:
        is_running.return_value = True

        window.close()

        assert window.isVisible()
        assert window._close_pending

        is_running.return_value = False

        posts_page.publishing_finished.emit()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=3000,
        )

    assert not window._close_pending


def test_main_window_closes_after_active_publishing_finishes(
    qtbot,
) -> None:
    """Keep the window open until a real publishing worker finishes."""
    from threading import Event
    from unittest.mock import Mock

    from socialflow.modules.posts.services.publish_post import PublishPost
    from socialflow.modules.posts.models.publish_request import PublishRequest
    from socialflow.modules.posts.controllers.publishing_controller import PublishingController

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    posts_page = window.main_content.posts_page

    started = Event()
    release = Event()

    publish_post = Mock(spec=PublishPost)

    def execute(_request, *, on_progress=None):
        assert callable(on_progress)
        started.set()

        if not release.wait(timeout=5):
            return ()

        return ()

    publish_post.execute.side_effect = execute

    controller = PublishingController(
        publish_post,
        parent=posts_page,
    )
    posts_page._publishing._publishing_controller = controller

    controller.finished.connect(
        posts_page.publishing_finished.emit
    )

    request = PublishRequest(
        post=Mock(),
        accounts=(),
    )

    try:
        controller.start(request)

        assert started.wait(timeout=2)
        assert posts_page.publishing_is_running

        window.close()

        assert window.isVisible()
        assert window._close_pending

        release.set()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=5000,
        )

        assert not posts_page.publishing_is_running
        publish_post.execute.assert_called_once()
        args, kwargs = publish_post.execute.call_args

        assert args == (request,)
        assert callable(kwargs["on_progress"])

    finally:
        release.set()
        controller.shutdown()


def test_main_window_closes_after_active_publishing_failure(
    qtbot,
) -> None:
    """Close the window after an active publishing worker fails."""
    from threading import Event
    from unittest.mock import Mock

    from socialflow.modules.posts.services.publish_post import PublishPost
    from socialflow.modules.posts.models.publish_request import PublishRequest
    from socialflow.modules.posts.controllers.publishing_controller import PublishingController

    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    posts_page = window.main_content.posts_page

    started = Event()
    release = Event()

    publish_post = Mock(spec=PublishPost)

    def execute(_request, *, on_progress=None):
        assert callable(on_progress)
        started.set()

        if not release.wait(timeout=5):
            raise TimeoutError("Publishing was not released.")

        raise RuntimeError("Unexpected publishing failure")

    publish_post.execute.side_effect = execute

    controller = PublishingController(
        publish_post,
        parent=posts_page,
    )
    posts_page._publishing._publishing_controller = controller

    controller.finished.connect(
        posts_page.publishing_finished.emit
    )

    request = PublishRequest(
        post=Mock(),
        accounts=(),
    )

    try:
        controller.start(request)

        qtbot.waitUntil(
            started.is_set,
            timeout=3000,
        )

        assert posts_page.publishing_is_running

        window.close()

        assert window.isVisible()
        assert window._close_pending

        release.set()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=5000,
        )

        assert not posts_page.publishing_is_running
        assert not window._close_pending

        publish_post.execute.assert_called_once()

    finally:
        release.set()
        controller.shutdown()


def test_main_window_repeated_close_during_publishing(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page
    posts_page = window.main_content.posts_page

    with (
        patch.object(
            type(posts_page),
            "publishing_is_running",
            new_callable=PropertyMock,
        ) as publishing_running,
        patch.object(posts_page, "shutdown") as posts_shutdown,
        patch.object(accounts_page, "shutdown") as accounts_shutdown,
    ):
        publishing_running.return_value = True

        window.close()
        window.close()

        assert window.isVisible()
        assert window._close_pending

        posts_shutdown.assert_not_called()
        accounts_shutdown.assert_not_called()

        publishing_running.return_value = False

        window._finish_pending_close()

        assert not window.isVisible()
        assert not window._close_pending

        posts_shutdown.assert_called_once()
        accounts_shutdown.assert_called_once()


def test_main_window_waits_for_both_background_operations(
    qtbot,
) -> None:
    """Close only after verification and publishing both finish."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page
    posts_page = window.main_content.posts_page

    with (
        patch.object(
            type(accounts_page),
            "verification_is_running",
            new_callable=PropertyMock,
        ) as verification_running,
        patch.object(
            type(posts_page),
            "publishing_is_running",
            new_callable=PropertyMock,
        ) as publishing_running,
        patch.object(
            accounts_page,
            "shutdown",
        ) as accounts_shutdown,
        patch.object(
            posts_page,
            "shutdown",
        ) as posts_shutdown,
    ):
        verification_running.return_value = True
        publishing_running.return_value = True

        window.close()

        assert window.isVisible()
        assert window._close_pending

        verification_running.return_value = False
        accounts_page.verification_finished.emit()

        assert window.isVisible()
        assert window._close_pending

        accounts_shutdown.assert_not_called()
        posts_shutdown.assert_not_called()

        publishing_running.return_value = False
        posts_page.publishing_finished.emit()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=3000,
        )

        assert not window._close_pending

        accounts_shutdown.assert_called_once_with()
        posts_shutdown.assert_called_once_with()


def test_main_window_repeated_close_with_both_operations(
    qtbot,
) -> None:
    """Repeated close requests wait for both workers."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page
    posts_page = window.main_content.posts_page

    with (
        patch.object(
            type(accounts_page),
            "verification_is_running",
            new_callable=PropertyMock,
        ) as verification_running,
        patch.object(
            type(posts_page),
            "publishing_is_running",
            new_callable=PropertyMock,
        ) as publishing_running,
        patch.object(
            accounts_page,
            "shutdown",
        ) as accounts_shutdown,
        patch.object(
            posts_page,
            "shutdown",
        ) as posts_shutdown,
    ):
        verification_running.return_value = True
        publishing_running.return_value = True

        # Multiple close requests while both are active.
        for _ in range(3):
            window.close()

        assert window.isVisible()
        assert window._close_pending

        accounts_shutdown.assert_not_called()
        posts_shutdown.assert_not_called()

        # Verification finishes first.
        verification_running.return_value = False
        accounts_page.verification_finished.emit()

        window.close()

        assert window.isVisible()
        assert window._close_pending

        accounts_shutdown.assert_not_called()
        posts_shutdown.assert_not_called()

        # Publishing finishes last.
        publishing_running.return_value = False
        posts_page.publishing_finished.emit()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=3000,
        )

        assert not window._close_pending

        # Shutdown must happen exactly once per page.
        accounts_shutdown.assert_called_once_with()
        posts_shutdown.assert_called_once_with()


def test_main_window_waits_when_publishing_finishes_first(
    qtbot,
) -> None:
    """Closing waits for verification when publishing finishes first."""
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    accounts_page = window.main_content.accounts_page
    posts_page = window.main_content.posts_page

    with (
        patch.object(
            type(accounts_page),
            "verification_is_running",
            new_callable=PropertyMock,
        ) as verification_running,
        patch.object(
            type(posts_page),
            "publishing_is_running",
            new_callable=PropertyMock,
        ) as publishing_running,
        patch.object(
            accounts_page,
            "shutdown",
        ) as accounts_shutdown,
        patch.object(
            posts_page,
            "shutdown",
        ) as posts_shutdown,
    ):
        verification_running.return_value = True
        publishing_running.return_value = True

        # User requests shutdown while both workers are active.
        window.close()

        assert window.isVisible()
        assert window._close_pending

        # Publishing finishes before verification.
        publishing_running.return_value = False
        posts_page.publishing_finished.emit()

        assert window.isVisible()
        assert window._close_pending

        accounts_shutdown.assert_not_called()
        posts_shutdown.assert_not_called()

        # Verification is the final active operation.
        verification_running.return_value = False
        accounts_page.verification_finished.emit()

        qtbot.waitUntil(
            lambda: not window.isVisible(),
            timeout=3000,
        )

        assert not window._close_pending

        accounts_shutdown.assert_called_once_with()
        posts_shutdown.assert_called_once_with()
