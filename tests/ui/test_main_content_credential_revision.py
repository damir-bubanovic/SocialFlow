"""MainContent credential revision tests."""

import pytest
from unittest.mock import Mock
from socialflow.application.credentials.revision_tracking_credential_store import (
    RevisionTrackingCredentialStore,
)
from socialflow.ui.main_content import MainContent

from tests.ui.main_content_fixtures import (
    isolate_socialflow_data as isolate_socialflow_data,
)


def test_main_content_wires_shared_revision_tracking_store(
    qtbot,
) -> None:
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        content.instagram_connection_verifier._credential_store
        is shared_store
    )

    for provider in ("wordpress", "facebook", "instagram"):
        save_service = getattr(
            page,
            f"_save_{provider}_credentials",
        )
        get_service = getattr(
            page,
            f"_get_{provider}_credentials",
        )
        delete_service = getattr(
            page,
            f"_delete_{provider}_credentials",
        )

        assert save_service is not None
        assert get_service is not None
        assert delete_service is not None

        assert (
            get_service._credential_store
            is shared_store
        )
        assert (
            delete_service._credential_store
            is shared_store
        )

        guarded_store = save_service._credential_store

        assert guarded_store is not shared_store
        assert (
            guarded_store._credential_store
            is shared_store
        )


def test_main_content_wires_verification_credential_revision_provider(
    qtbot,
) -> None:
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )


def test_main_content_wires_shared_credential_revision_bridge(
    qtbot,
) -> None:
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    try:
        assert bridge._credential_store is shared_store

        assert bridge.thread() == page.thread()

        assert not bridge._closed

        assert any(
            listener is bridge._listener
            for listener in shared_store._listeners
        )

        assert page._credential_revision_provider == (
            shared_store.stable_revision
        )

        assert page._verification._credential_revision_provider == (
            shared_store.stable_revision
        )

    finally:
        bridge.close()


@pytest.mark.parametrize(
    "shutdown_scenario",
    [
        "explicit_shutdown",
        "repeated_shutdown",
        "page_close",
        "shutdown_ordering",
    ],
)
def test_main_content_closes_credential_revision_bridge(qtbot, monkeypatch, shutdown_scenario):
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    try:
        assert bridge._credential_store is shared_store

        assert not bridge._closed

        assert any(
            listener is bridge._listener
            for listener in shared_store._listeners
        )

        def assert_bridge_closed():
            assert bridge._closed

            assert not any(
                listener is bridge._listener
                for listener in shared_store._listeners
            )

        if shutdown_scenario == "explicit_shutdown":
            page.shutdown()

        elif shutdown_scenario == "repeated_shutdown":
            page.shutdown()
            assert_bridge_closed()

            page.shutdown()

        elif shutdown_scenario == "page_close":
            assert page.close()

        elif shutdown_scenario == "shutdown_ordering":
            controllers = (
                page._verification_controller,
                page._facebook_verification_controller,
                page._instagram_verification_controller,
                page._facebook_discovery_controller,
            )

            assert all(
                controller is not None
                for controller in controllers
            )

            shutdown_calls = []

            for controller in controllers:
                original_shutdown = controller.shutdown

                def observe_shutdown(
                    shutdown_callback=original_shutdown,
                ):
                    shutdown_calls.append(
                        (
                            bridge._closed,
                            not any(
                                listener is bridge._listener
                                for listener in shared_store._listeners
                            ),
                        )
                    )

                    shutdown_callback()

                monkeypatch.setattr(
                    controller,
                    "shutdown",
                    Mock(side_effect=observe_shutdown),
                )

            page.shutdown()

            assert shutdown_calls == [
                (True, True),
                (True, True),
                (True, True),
                (True, True),
            ]

        else:
            raise AssertionError(shutdown_scenario)

        assert_bridge_closed()

    finally:
        # Keep the RED regression isolated even when
        # production shutdown does not close the bridge.
        bridge.close()


@pytest.mark.parametrize(
    "mutation_thread",
    ["gui", "background"],
)
@pytest.mark.parametrize(
    "operation",
    ["save", "delete"],
)
@pytest.mark.parametrize(
    "relationship",
    ["same_key", "unrelated_key"],
)
def test_main_content_delivers_credential_revision_events(
    qtbot,
    monkeypatch,
    mutation_thread,
    operation,
    relationship,
):
    """Verification must use the shared credential revision tracker."""
    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page

    shared_store = (
        content.facebook_connection_verifier._credential_store
    )

    assert isinstance(
        shared_store,
        RevisionTrackingCredentialStore,
    )

    assert (
        page._credential_revision_provider
        == shared_store.stable_revision
    )

    assert (
        page._verification._credential_revision_provider
        == shared_store.stable_revision
    )

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    bridge = page._credential_revision_bridge

    assert isinstance(bridge, CredentialRevisionBridge)

    from threading import Thread

    from PySide6.QtCore import QThread

    from tests.application.test_revision_tracking_credential_store import (
        InMemoryCredentialStore,
    )

    try:
        assert bridge._credential_store is shared_store

        # Replace only the underlying keyring backend.
        # Keep the actual production tracker and bridge.
        backend = InMemoryCredentialStore()

        monkeypatch.setattr(
            shared_store,
            "_credential_store",
            backend,
        )

        key = "wordpress:revision-event-account:application_password"
        other_key = "wordpress:other-event-account:application_password"

        shared_store.save(key, "original-test-secret")
        shared_store.save(other_key, "unrelated-test-secret")

        # Deliver initial setup events before binding feedback.
        qtbot.waitUntil(
            lambda: shared_store.stable_revision(key) == 1
            and shared_store.stable_revision(other_key) == 1,
            timeout=1000,
        )

        from PySide6.QtCore import QCoreApplication

        QCoreApplication.processEvents()

        status = page.account_status

        status.show_success_message("Verification succeeded.")

        original_revision = shared_store.stable_revision(key)

        assert original_revision == 1

        presentation_id = status.bind_verification_context(
            key,
            original_revision,
        )

        assert presentation_id is not None

        original_context = status.verification_context
        original_text = status.text()
        original_status = status.property("status")

        received_events = []
        handling_threads = []

        coordinator = page._verification

        original_handler = (
            coordinator.handle_credential_revision_changed
        )

        def observe_handler(event_key, event_revision):
            received_events.append(
                (event_key, event_revision)
            )

            handling_threads.append(
                QThread.currentThread()
            )

            original_handler(
                event_key,
                event_revision,
            )

        monkeypatch.setattr(
            coordinator,
            "handle_credential_revision_changed",
            observe_handler,
        )

        mutation_key = (
            key
            if relationship == "same_key"
            else other_key
        )

        previous_revision = (
            shared_store.stable_revision(mutation_key)
        )

        assert previous_revision == 1

        worker_errors = []

        def mutate():
            try:
                if operation == "save":
                    shared_store.save(
                        mutation_key,
                        "replacement-test-secret",
                    )

                elif operation == "delete":
                    shared_store.delete(mutation_key)

                else:
                    raise AssertionError(operation)

            except BaseException as error:
                worker_errors.append(error)

        # Observe actual bridge delivery independently
        # of the missing production forwarding connection.
        bridge_events = []

        bridge.revision_changed.connect(
            lambda event_key, event_revision:
                bridge_events.append(
                    (event_key, event_revision)
                )
        )

        if mutation_thread == "gui":
            mutate()

        elif mutation_thread == "background":
            worker = Thread(
                target=mutate,
                daemon=True,
            )

            worker.start()
            worker.join(timeout=5)

            assert not worker.is_alive()

        else:
            raise AssertionError(mutation_thread)

        assert not worker_errors

        expected_revision = previous_revision + 1

        assert (
            shared_store.stable_revision(mutation_key)
            == expected_revision
        )

        qtbot.waitUntil(
            lambda: len(bridge_events) >= 1,
            timeout=1000,
        )

        assert bridge_events == [
            (mutation_key, expected_revision),
        ]

        # The production page must forward the delivered
        # bridge event to the verification coordinator.
        assert received_events == [
            (mutation_key, expected_revision),
        ]

        assert handling_threads == [
            page.thread(),
        ]

        if relationship == "same_key":
            assert status.verification_context is None
            assert status.text() == ""
            assert status.property("status") == ""

        else:
            assert status.verification_context == original_context
            assert status.text() == original_text
            assert status.property("status") == original_status

        assert "original-test-secret" not in status.text()
        assert "replacement-test-secret" not in status.text()

    finally:
        page.shutdown()
        bridge.close()


@pytest.mark.parametrize(
    "failure_type",
    [RuntimeError, KeyboardInterrupt, SystemExit],
)
def test_main_content_closes_credential_bridge_on_constructor_failure(
    qtbot,
    monkeypatch,
    failure_type,
) -> None:
    """Failed AccountsPage construction must release its bridge."""
    assert qtbot is not None
    from importlib import import_module

    from socialflow.ui.credential_revision_bridge import (
        CredentialRevisionBridge,
    )

    main_content_module = import_module(
        "socialflow.ui.main_content"
    )

    captured_bridges = []
    unrelated_events = []

    def unrelated_listener(event_key, event_revision):
        unrelated_events.append((event_key, event_revision))

    failure = failure_type(
        "Test AccountsPage construction failure."
    )

    def fail_accounts_page(*_args, **kwargs):
        constructed_bridge = kwargs["credential_revision_bridge"]

        captured_bridges.append(constructed_bridge)

        assert isinstance(
            constructed_bridge,
            CredentialRevisionBridge,
        )

        constructed_store = constructed_bridge._credential_store

        assert isinstance(
            constructed_store,
            RevisionTrackingCredentialStore,
        )

        assert not constructed_bridge._closed

        assert any(
            listener is constructed_bridge._listener
            for listener in constructed_store._listeners
        )

        constructed_store.subscribe(unrelated_listener)

        raise failure

    monkeypatch.setattr(
        main_content_module,
        "AccountsPage",
        fail_accounts_page,
    )

    try:
        with pytest.raises(failure_type) as caught:
            MainContent()

        assert caught.value is failure

        assert len(captured_bridges) == 1

        bridge = captured_bridges[0]
        store = bridge._credential_store

        # Constructor failure must close the bridge.
        assert bridge._closed

        # The exact registered listener must be released.
        assert not any(
            listener is bridge._listener
            for listener in store._listeners
        )

        # Cleanup must not remove unrelated listeners.
        assert any(
            listener is unrelated_listener
            for listener in store._listeners
        )

    finally:
        for bridge in captured_bridges:
            bridge.close()

            bridge._credential_store.unsubscribe(
                unrelated_listener,
            )


def test_accounts_page_destruction_releases_credential_bridge(
    qtbot,
) -> None:
    """QObject destruction must release credential subscriptions."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid

    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    bridge = page._credential_revision_bridge
    store = bridge._credential_store

    listener = bridge._listener

    def unrelated_listener(_key, _revision):
        pass

    store.subscribe(unrelated_listener)

    try:
        assert isValid(page)
        assert isValid(bridge)
        assert not bridge._closed

        assert any(
            existing is listener
            for existing in store._listeners
        )

        # Destroy the actual QObject without calling shutdown()
        # or triggering its closeEvent().
        page.deleteLater()

        QCoreApplication.sendPostedEvents(
            page,
            QEvent.Type.DeferredDelete,
        )

        assert not isValid(page)

        # Destruction must release the exact registered listener.
        assert not any(
            existing is listener
            for existing in store._listeners
        )

        # Unrelated subscriptions must remain intact.
        assert any(
            existing is unrelated_listener
            for existing in store._listeners
        )

        # A surviving bridge must no longer accept events.
        if isValid(bridge):
            assert bridge._closed

    finally:
        if isValid(bridge):
            bridge.close()

        store.unsubscribe(listener)
        store.unsubscribe(unrelated_listener)


@pytest.mark.parametrize(
    "lifecycle",
    ["shutdown", "close", "destruction"],
)
def test_main_content_suppresses_pending_credential_events_on_shutdown(
    qtbot,
    monkeypatch,
    lifecycle,
) -> None:
    """Pending credential events must not survive page shutdown."""
    from PySide6.QtCore import QCoreApplication, QEvent
    from shiboken6 import isValid

    from tests.application.test_revision_tracking_credential_store import (
        InMemoryCredentialStore,
    )

    content = MainContent()
    qtbot.addWidget(content)

    page = content.accounts_page
    bridge = page._credential_revision_bridge
    store = bridge._credential_store

    listener = bridge._listener

    monkeypatch.setattr(
        store,
        "_credential_store",
        InMemoryCredentialStore(),
    )

    bridge_events = []
    coordinator_events = []
    unrelated_events = []

    def observe_bridge(event_key, event_revision):
        bridge_events.append((event_key, event_revision))

    def observe_coordinator(event_key, event_revision):
        coordinator_events.append((event_key, event_revision))

    def unrelated_listener(event_key, event_revision):
        unrelated_events.append((event_key, event_revision))

    bridge.revision_changed.connect(observe_bridge)

    monkeypatch.setattr(
        page._verification,
        "handle_credential_revision_changed",
        observe_coordinator,
    )

    store.subscribe(unrelated_listener)

    key = "wordpress:test-account:application_password"

    try:
        assert not bridge._closed

        assert any(
            existing is listener
            for existing in store._listeners
        )

        # A real tracked mutation queues a bridge event.
        store.save(key, "test-credential")

        assert store.stable_revision(key) == 1
        assert unrelated_events == [(key, 1)]

        # The queued Qt event has not been delivered yet.
        assert bridge_events == []
        assert coordinator_events == []

        if lifecycle == "shutdown":
            page.shutdown()

        elif lifecycle == "close":
            page.close()

        elif lifecycle == "destruction":
            page.deleteLater()

            QCoreApplication.sendPostedEvents(
                page,
                QEvent.Type.DeferredDelete,
            )

            assert not isValid(page)

        assert bridge._closed

        assert not any(
            existing is listener
            for existing in store._listeners
        )

        assert any(
            existing is unrelated_listener
            for existing in store._listeners
        )

        # Explicitly deliver previously queued bridge calls.
        QCoreApplication.sendPostedEvents(
            bridge,
            QEvent.Type.MetaCall,
        )

        QCoreApplication.processEvents()

        assert bridge_events == []
        assert coordinator_events == []

        # Subsequent mutations must not reactivate the bridge.
        store.delete(key)

        assert store.stable_revision(key) == 2

        assert unrelated_events == [
            (key, 1),
            (key, 2),
        ]

        QCoreApplication.sendPostedEvents(
            bridge,
            QEvent.Type.MetaCall,
        )

        QCoreApplication.processEvents()

        assert bridge_events == []
        assert coordinator_events == []

    finally:
        if isValid(page):
            page.shutdown()

        if isValid(bridge):
            bridge.close()

        store.unsubscribe(listener)
        store.unsubscribe(unrelated_listener)
